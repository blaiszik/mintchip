import React, { useLayoutEffect, useRef, useState } from "react";
import {
  AbsoluteFill,
  Composition,
  Easing,
  interpolate,
  useCurrentFrame,
} from "remotion";
import assets from "./assets.json";

// README hero GIF for mintchip ("One command. Every surface.").
// Native 1280x720 @ 15 fps. Sized for a README that shows it ~850 px wide (0.66x):
// body text >= 20 px, key lines >= 26 px, content fills the frame.
// Every transcript, chip, table and warning is real output stored in assets.json by
// make_assets.py; the commands typed on screen are the commands that produced it.

export const WIDTH = 1280;
export const HEIGHT = 720;
export const FPS = 15;

// Beat timeline (frames @ 15 fps)
const B = {
  wall: [0, 42] as const, // 0.0 - 2.8 s
  term: [42, 114] as const, // 2.8 - 7.6 s
  html: [114, 184] as const, // 7.6 - 12.27 s
  distort: [184, 244] as const, // 12.27 - 16.27 s
  end: [244, 276] as const, // 16.27 - 18.4 s
};
export const DURATION = B.end[1];

// Beat 2 milestones (relative to B.term[0])
const T_TABLE = 7;
const T_SCAN = 18;
const T_MD = 44;
// Beat 3 milestones (relative to B.html[0])
const H_MOVE = 4;
const H_CLICK = 14;
const H_CLOSE = 38;
const H_WIPE = [42, 54] as const;

const C = {
  bg: "#0B1020",
  panel: "#11192E",
  term: "#0D1426",
  termBar: "#131D35",
  line: "#263659",
  ink: "#F1F5FC",
  muted: "#A3B0C9",
  dim: "#7B8CA8",
  mint: "#34D8A0",
  mintDark: "#149E70",
  blue: "#7FB2FF",
  amber: "#F6B941",
  red: "#FF6B78",
  page: "#FFFFFF",
  pageInk: "#1A1D21",
  pageMuted: "#5B6570",
  pageLine: "#E2E7EE",
  bubble: "#EEF1F5",
  darkPage: "#14181F",
  darkInk: "#E6E9EE",
  darkMuted: "#97A3B6",
  darkLine: "#2A3241",
  darkBar: "#1B212C",
};

const SANS =
  '-apple-system, "SF Pro Display", "Helvetica Neue", Helvetica, Arial, sans-serif';
const UI = 'system-ui, -apple-system, "Segoe UI", Helvetica, Arial, sans-serif';
const MONO = '"SF Mono", Menlo, "JetBrains Mono", Consolas, monospace';

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const ease = Easing.bezier(0.33, 0, 0.2, 1);
const ramp = (f: number, a: number, b: number) =>
  interpolate(f, [a, b], [0, 1], { ...clamp, easing: ease });
const within = (f: number, [a, b]: readonly [number, number]) => f >= a && f < b;

// Stage window under the caption row
const WIN = { x: 40, y: 104, w: 1200, h: 592, bar: 40 };

type AnsiSpan = { t: string; c: string | null; dim: boolean; b: boolean };
type Pt = { x: number; y: number; w: number; h: number };

const ANSI_COLORS: Record<string, string> = {
  green: C.mint,
  red: C.red,
  amber: C.amber,
  blue: C.blue,
  cyan: "#5EEAD4",
};

const spanColor = (s: AnsiSpan) =>
  s.c ? (ANSI_COLORS[s.c] ?? s.c) : s.dim ? C.dim : C.ink;

const AnsiSpans: React.FC<{
  spans: AnsiSpan[];
  zeroRef?: React.RefObject<HTMLSpanElement | null>;
}> = ({ spans, zeroRef }) => (
  <>
    {spans.map((s, i) => {
      const style = { color: spanColor(s), fontWeight: s.b ? 700 : 400 };
      if (zeroRef && s.t.includes("│")) {
        const idx = s.t.indexOf("│");
        return (
          <span key={i} style={style}>
            {s.t.slice(0, idx)}
            <span ref={zeroRef}>│</span>
            {s.t.slice(idx + 1)}
          </span>
        );
      }
      return (
        <span key={i} style={style}>
          {s.t}
        </span>
      );
    })}
  </>
);

const Html: React.FC<{ html: string; style?: React.CSSProperties }> = React.memo(
  ({ html, style }) => <div style={style} dangerouslySetInnerHTML={{ __html: html }} />,
);

const CursorIcon: React.FC<{ x: number; y: number; press: number }> = ({ x, y, press }) => (
  <svg
    width={30}
    height={35}
    viewBox="0 0 22 26"
    style={{
      position: "absolute",
      left: x - 4,
      top: y - 2,
      zIndex: 40,
      transform: `scale(${1 - press * 0.14})`,
      transformOrigin: "4px 2px",
    }}
  >
    <path
      d="M3 2 L3 21 L8 16.5 L11.5 24 L14.6 22.6 L11.2 15.3 L18 15.3 Z"
      fill="#111827"
      stroke="#FFFFFF"
      strokeWidth={1.8}
      strokeLinejoin="round"
    />
  </svg>
);

const relPos = (el: Element, root: HTMLElement): Pt => {
  const o = root.getBoundingClientRect();
  const s = o.width / root.offsetWidth || 1;
  const b = el.getBoundingClientRect();
  return { x: (b.left - o.left) / s, y: (b.top - o.top) / s, w: b.width / s, h: b.height / s };
};

const Dots: React.FC = () => (
  <>
    {["#FF5F57", "#FEBC2E", "#28C840"].map((c) => (
      <span
        key={c}
        style={{ width: 12, height: 12, borderRadius: 6, background: c, display: "inline-block" }}
      />
    ))}
  </>
);

const Tag: React.FC<{ color: string; bg: string; children: React.ReactNode }> = ({
  color,
  bg,
  children,
}) => (
  <span
    style={{
      padding: "3px 12px",
      borderRadius: 999,
      background: bg,
      border: `1.5px solid ${color}`,
      color,
      fontFamily: MONO,
      fontSize: 16,
      fontWeight: 700,
      whiteSpace: "nowrap",
    }}
  >
    {children}
  </span>
);

const Prompt: React.FC<{ cmd: string; size?: number }> = ({ cmd, size }) => (
  <div style={{ fontSize: size, whiteSpace: "pre-wrap" }}>
    <span style={{ color: C.mint, fontWeight: 700 }}>$ </span>
    <span style={{ color: C.ink }}>{cmd}</span>
  </div>
);

// ============================================================================
// Caption row (beats 1-4)
// ============================================================================

const CAPTIONS = [
  {
    at: B.wall,
    accent: C.amber,
    title: `${assets.numbers_before} numbers in one reply.`,
    sub: "An agent's CI and benchmark report, as it usually reads.",
  },
  {
    at: B.term,
    accent: C.mint,
    title: "One command. Every surface.",
    sub: "Chips inside the sentence, one shared scale down the table.",
  },
  {
    at: B.html,
    accent: C.mint,
    title: "Same data, as HTML.",
    sub: "Click a chip for n, IQR and outliers; light and dark follow the page.",
  },
  {
    at: B.distort,
    accent: C.amber,
    title: "Distortions are announced.",
    sub: "The 240 ms outlier is clipped to keep the scale, then marked and named.",
  },
] as const;

const CaptionRow: React.FC<{ frame: number }> = ({ frame }) => {
  const idx = CAPTIONS.findIndex((c) => within(frame, c.at));
  const cap = CAPTIONS[idx];
  const [a, b] = cap.at;
  const inP = idx === 0 ? 1 : ramp(frame, a, a + 5);
  const outP = 1 - ramp(frame, b - 4, b);
  return (
    <div
      style={{
        position: "absolute",
        left: WIN.x,
        top: 0,
        width: WIN.w,
        height: WIN.y,
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        fontFamily: SANS,
      }}
    >
      <div
        style={{
          opacity: inP * outP,
          transform: `translateY(${(1 - inP) * 8}px)`,
          display: "flex",
          flexDirection: "column",
          gap: 4,
        }}
      >
        <div
          style={{
            color: C.ink,
            fontSize: 36,
            fontWeight: 780,
            letterSpacing: -0.8,
            lineHeight: 1.1,
          }}
        >
          <span style={{ color: cap.accent }}>■ </span>
          {cap.title}
        </div>
        <div style={{ color: C.muted, fontSize: 21, lineHeight: 1.3 }}>{cap.sub}</div>
      </div>
      <div style={{ display: "flex", flexDirection: "column", alignItems: "flex-end", gap: 10 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
          <div style={{ width: 16, height: 16, borderRadius: 4, background: C.mint }} />
          <span style={{ fontFamily: MONO, fontSize: 24, fontWeight: 700, color: C.ink }}>
            mintchip
          </span>
        </div>
        <div style={{ display: "flex", gap: 6 }}>
          {CAPTIONS.map((c, i) => (
            <div
              key={i}
              style={{
                width: 34,
                height: 5,
                borderRadius: 3,
                background: i === idx ? c.accent : i < idx ? "#2F6F5C" : C.line,
              }}
            />
          ))}
        </div>
      </div>
    </div>
  );
};

// ============================================================================
// Beat 1: Wall of numbers
// ============================================================================

const WallBeat: React.FC<{ frame: number }> = ({ frame }) => {
  const out = 1 - ramp(frame, B.wall[1] - 4, B.wall[1]);
  const parts = assets.before_text.split(/([-+−]?\d+(?:\.\d+)?)/);
  let numIdx = 0;
  const nodes = parts.map((p, i) => {
    if (i % 2 === 0) return <span key={i}>{p}</span>;
    const lit = frame >= 2 + numIdx * 0.45;
    numIdx += 1;
    return (
      <span
        key={i}
        style={{
          background: lit ? "#FDE68A" : "transparent",
          borderRadius: 3,
          boxShadow: lit ? "0 0 0 2px #FDE68A" : "none",
        }}
      >
        {p}
      </span>
    );
  });

  const cmdIn = ramp(frame, 22, 28);
  const cmd = assets.render_ansi.cmd;
  const typed = Math.round(interpolate(frame, [24, 34], [0, cmd.length], clamp));

  return (
    <div
      style={{
        position: "absolute",
        left: WIN.x,
        top: WIN.y,
        width: WIN.w,
        height: WIN.h,
        background: C.page,
        borderRadius: 14,
        overflow: "hidden",
        color: C.pageInk,
        fontFamily: UI,
        opacity: out,
      }}
    >
      <div
        style={{
          height: WIN.bar,
          borderBottom: `1px solid ${C.pageLine}`,
          display: "flex",
          alignItems: "center",
          padding: "0 16px",
          gap: 8,
          background: "#F6F8FA",
        }}
      >
        <Dots />
        <span
          style={{
            flex: 1,
            textAlign: "center",
            fontSize: 16,
            color: C.pageMuted,
            marginRight: 60,
          }}
        >
          coding agent · parser benchmark (synthetic data)
        </span>
      </div>
      <div style={{ padding: "20px 36px 0", display: "flex", flexDirection: "column", gap: 14 }}>
        <div style={{ display: "flex", justifyContent: "flex-end" }}>
          <div
            style={{
              background: C.bubble,
              borderRadius: 18,
              padding: "8px 18px",
              fontSize: 21,
            }}
          >
            How did CI and the parser benchmark go?
          </div>
        </div>
        <p style={{ margin: 0, fontSize: 24, lineHeight: 1.6 }}>{nodes}</p>
      </div>

      {/* The one command that replaces it */}
      <div
        style={{
          position: "absolute",
          left: 28,
          right: 28,
          bottom: 22,
          opacity: cmdIn,
          transform: `translateY(${(1 - cmdIn) * 14}px)`,
          background: C.term,
          border: `2px solid ${C.mint}`,
          borderRadius: 12,
          padding: "14px 20px",
          fontFamily: MONO,
          fontSize: 26,
          fontWeight: 600,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
        }}
      >
        <span>
          <span style={{ color: C.mint, fontWeight: 700 }}>$ </span>
          <span style={{ color: C.ink }}>{cmd.slice(0, typed)}</span>
          {typed < cmd.length && <span style={{ color: C.mint }}>▌</span>}
        </span>
        <span style={{ color: C.mint, fontSize: 20 }}>zero dependencies</span>
      </div>
    </div>
  );
};

// ============================================================================
// Beat 2: Terminal ANSI + shared-scale table, then the same table as Markdown
// ============================================================================

const TermBeat: React.FC<{ frame: number }> = ({ frame }) => {
  const f = frame - B.term[0];
  const dur = B.term[1] - B.term[0];
  const fadeIn = ramp(f, 0, 2);
  const fadeOut = 1 - ramp(f, dur - 3, dur);

  const boxRef = useRef<HTMLDivElement>(null);
  const zeroRef = useRef<HTMLSpanElement>(null);
  const [zero, setZero] = useState<{ x: number; w: number } | null>(null);
  useLayoutEffect(() => {
    if (!boxRef.current || !zeroRef.current) return;
    const p = relPos(zeroRef.current, boxRef.current);
    setZero({ x: p.x, w: p.w });
  }, []);

  const lines = assets.table_ansi.lines as AnsiSpan[][];
  const tableIn = ramp(f, T_TABLE, T_TABLE + 3);
  const scanIn = ramp(f, T_SCAN, T_SCAN + 4) * (1 - ramp(f, T_MD - 4, T_MD));
  const scanP = ramp(f, T_SCAN, T_SCAN + 10);
  const regHi = ramp(f, T_SCAN + 8, T_SCAN + 12) * (1 - ramp(f, T_MD - 4, T_MD));
  // ANSI table fades out, then its Markdown form fades in (no overlapping text)
  const ansiOut = ramp(f, T_MD - 2, T_MD - 0.5);
  const md = ramp(f, T_MD - 0.5, T_MD + 1.5);
  const LINE = 35; // table line height
  const bodyTop = 3 * LINE + 12; // 3 header lines + padding

  return (
    <div
      style={{
        position: "absolute",
        left: WIN.x,
        top: WIN.y,
        width: WIN.w,
        height: WIN.h,
        background: C.term,
        borderRadius: 14,
        border: `1.5px solid ${C.line}`,
        overflow: "hidden",
        color: C.ink,
        fontFamily: MONO,
        boxSizing: "border-box",
        opacity: fadeIn * fadeOut,
      }}
    >
      <div
        style={{
          height: WIN.bar,
          borderBottom: `1px solid ${C.line}`,
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "0 16px",
          background: C.termBar,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Dots />
          <span style={{ marginLeft: 8, fontFamily: SANS, fontSize: 16, color: C.muted }}>
            zsh — parser-bench
          </span>
        </div>
        {md > 0.01 ? (
          <Tag color={C.blue} bg="#1A2B4C">
            --format md · paste into a PR
          </Tag>
        ) : (
          <Tag color={C.mint} bg="#122624">
            --format ansi
          </Tag>
        )}
      </div>

      <div style={{ padding: "16px 28px", fontSize: 21, lineHeight: 1.45 }}>
        <Prompt cmd={assets.render_ansi.cmd} />
        <div style={{ marginTop: 4, whiteSpace: "pre-wrap" }}>
          <AnsiSpans spans={assets.render_ansi.spans as AnsiSpan[]} />
        </div>

        <div style={{ marginTop: 18, opacity: tableIn, position: "relative" }}>
          {/* ANSI table */}
          <div style={{ opacity: 1 - ansiOut, position: md > 0.01 ? "absolute" : "relative" }}>
            <Prompt cmd={assets.table_ansi.cmd} />
            <div
              ref={boxRef}
              style={{
                position: "relative",
                marginTop: 10,
                padding: "6px 16px",
                borderRadius: 10,
                background: "#0A101E",
                border: `1.5px solid ${scanIn > 0.1 ? "#1E4D45" : "#1A2540"}`,
                fontSize: 26,
                lineHeight: `${LINE}px`,
                whiteSpace: "pre",
                display: "inline-block",
                minWidth: 1000,
                boxSizing: "border-box",
              }}
            >
              {zero && scanIn > 0.02 && (
                <>
                  <div
                    style={{
                      position: "absolute",
                      left: zero.x - 5,
                      top: bodyTop - 6,
                      width: zero.w + 10,
                      height: 5 * LINE * scanP,
                      background: "rgba(52, 216, 160, 0.18)",
                      borderRadius: 4,
                      opacity: scanIn,
                    }}
                  />
                  <div
                    style={{
                      position: "absolute",
                      left: zero.x + zero.w + 20,
                      top: bodyTop + LINE * 1.2,
                      color: C.mint,
                      fontFamily: SANS,
                      fontSize: 21,
                      fontWeight: 700,
                      opacity: scanIn,
                      whiteSpace: "nowrap",
                    }}
                  >
                    ← one zero line, one scale
                  </div>
                </>
              )}
              {lines.map((spans, i) => {
                const isRegression = i === 6; // nested.json (+5%)
                return (
                  <div
                    key={i}
                    style={{
                      position: "relative",
                      opacity: ramp(f, T_TABLE + i * 0.8, T_TABLE + 2 + i * 0.8),
                      color: i < 3 ? C.muted : C.ink,
                      background: isRegression
                        ? `rgba(246, 185, 65, ${0.16 * regHi})`
                        : "transparent",
                      borderRadius: 5,
                      margin: "0 -8px",
                      padding: "0 8px",
                    }}
                  >
                    <AnsiSpans spans={spans} zeroRef={i === 3 ? zeroRef : undefined} />
                    {isRegression && regHi > 0.05 && (
                      <span
                        style={{
                          position: "absolute",
                          left: zero ? zero.x + zero.w + 80 : 760,
                          opacity: regHi,
                          color: C.amber,
                          fontFamily: SANS,
                          fontSize: 21,
                          fontWeight: 700,
                        }}
                      >
                        ← the regression: right of 0
                      </span>
                    )}
                  </div>
                );
              })}
            </div>
          </div>

          {/* Markdown form of the same table */}
          {md > 0.01 && (
            <div
              style={{
                position: "relative",
                top: 0,
                left: 0,
                opacity: md,
                transform: `translateY(${(1 - md) * 10}px)`,
              }}
            >
              <Prompt cmd={assets.table_md.cmd} />
              <div
                style={{
                  marginTop: 10,
                  padding: "10px 16px",
                  borderRadius: 10,
                  background: "#0F1830",
                  border: `1.5px solid #2B4170`,
                  fontSize: 22,
                  lineHeight: 1.55,
                  color: "#D5DEEC",
                  whiteSpace: "pre",
                }}
              >
                {(assets.table_md.lines as string[]).join("\n")}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

// ============================================================================
// Beat 3: Same data as --format html (popover + light/dark wipe)
// ============================================================================

const HtmlDoc: React.FC<{
  scheme: "light" | "dark";
  proseRef?: React.RefObject<HTMLDivElement | null>;
}> = ({ scheme, proseRef }) => {
  const dark = scheme === "dark";
  return (
    <div
      className="mc-page"
      data-mc-scheme={scheme}
      style={{
        position: "absolute",
        inset: 0,
        background: dark ? C.darkPage : C.page,
        color: dark ? C.darkInk : C.pageInk,
        fontFamily: UI,
        padding: "22px 40px",
        boxSizing: "border-box",
      }}
    >
      <div ref={proseRef}>
        <Html
          html={assets.render_html.stdout}
          style={{ fontSize: 24, lineHeight: 1.7 }}
        />
      </div>
      <div
        className="mc-demo-table"
        style={{
          marginTop: 10,
          padding: "10px 24px 4px",
          borderRadius: 12,
          background: dark ? "#191F29" : "#F8FAFC",
          border: `1px solid ${dark ? C.darkLine : C.pageLine}`,
        }}
      >
        <Html html={assets.table_html.stdout} />
      </div>
    </div>
  );
};

const HtmlBeat: React.FC<{ frame: number }> = ({ frame }) => {
  const f = frame - B.html[0];
  const dur = B.html[1] - B.html[0];
  const fadeIn = ramp(f, 0, 2);
  const fadeOut = 1 - ramp(f, dur - 3, dur);

  const stageRef = useRef<HTMLDivElement>(null);
  const proseRef = useRef<HTMLDivElement>(null);
  const [pts, setPts] = useState<{ chip?: Pt; pop?: string }>({});
  useLayoutEffect(() => {
    if (!stageRef.current || !proseRef.current) return;
    const open = proseRef.current.querySelector(".mc-dist .mc-open");
    const pop = proseRef.current.querySelector(".mc-dist .mc-pop");
    setPts({ chip: open ? relPos(open, stageRef.current) : undefined, pop: pop?.innerHTML });
  }, []);

  const active = f >= H_CLICK - 2 && f < H_CLOSE;
  useLayoutEffect(() => {
    const open = proseRef.current?.querySelector<HTMLElement>(".mc-dist .mc-open");
    if (!open) return;
    open.style.textDecoration = active ? "underline dotted 2px" : "none";
    open.style.textUnderlineOffset = ".22em";
  }, [active]);

  const cursorP = ramp(f, H_MOVE, H_CLICK - 2);
  const press = interpolate(f, [H_CLICK - 2, H_CLICK, H_CLICK + 3], [0, 1, 0], clamp);
  const chip = pts.chip;
  const curX = chip
    ? interpolate(cursorP, [0, 1], [chip.x + chip.w + 160, chip.x + chip.w * 0.7])
    : 0;
  const curY = chip
    ? interpolate(cursorP, [0, 1], [chip.y + 150, chip.y + chip.h * 0.55])
    : 0;
  const popOpacity = ramp(f, H_CLICK + 1, H_CLICK + 4) * (1 - ramp(f, H_CLOSE - 3, H_CLOSE));

  const wipe = ramp(f, H_WIPE[0], H_WIPE[1]);
  const wiping = wipe > 0.005 && wipe < 0.995;
  const dark = wipe >= 0.995;

  return (
    <div
      style={{
        position: "absolute",
        left: WIN.x,
        top: WIN.y,
        width: WIN.w,
        height: WIN.h,
        background: dark ? C.darkPage : C.page,
        borderRadius: 14,
        overflow: "hidden",
        opacity: fadeIn * fadeOut,
      }}
    >
      <style>
        {assets.css}
        {`
          .mc-demo-table table.mc-table { width: 100%; font-size: 25px; }
          .mc-demo-table table.mc-table th,
          .mc-demo-table table.mc-table td { padding-top: 0.3em; padding-bottom: 0.3em; }
          .mc-demo-table table.mc-table .mc-scale > th { font-size: 20px !important; }
          .mc-demo-table .mc-scale .mc-graph { font-size: 20px !important; }
        `}
      </style>
      <div
        style={{
          height: WIN.bar,
          borderBottom: `1px solid ${dark ? C.darkLine : C.pageLine}`,
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "0 16px",
          background: dark ? C.darkBar : "#F6F8FA",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Dots />
          <span
            style={{
              marginLeft: 8,
              fontFamily: UI,
              fontSize: 16,
              color: dark ? C.darkMuted : C.pageMuted,
            }}
          >
            report.html · mintchip render --format html + mintchip table --format html
          </span>
        </div>
        <Tag
          color={dark ? C.mint : C.mintDark}
          bg={dark ? "#132925" : "#ECFDF5"}
        >
          {dark ? "dark page" : "light page"}
        </Tag>
      </div>

      <div
        ref={stageRef}
        style={{ position: "relative", width: "100%", height: WIN.h - WIN.bar, overflow: "hidden" }}
      >
        <HtmlDoc scheme="light" proseRef={proseRef} />
        {wipe > 0.001 && (
          <div
            style={{
              position: "absolute",
              inset: 0,
              clipPath: `inset(0 ${(1 - wipe) * 100}% 0 0)`,
              zIndex: 10,
            }}
          >
            <HtmlDoc scheme="dark" />
          </div>
        )}
        {wiping && (
          <div
            style={{
              position: "absolute",
              top: 0,
              bottom: 0,
              left: `${wipe * 100}%`,
              width: 4,
              marginLeft: -2,
              background: C.mint,
              zIndex: 25,
            }}
          />
        )}

        {chip && pts.pop && popOpacity > 0.01 && (
          <div
            className="mc-page"
            data-mc-scheme="light"
            style={{
              position: "absolute",
              left: Math.max(24, Math.min(chip.x - 8, WIN.w - 470)),
              top: chip.y + chip.h + 8,
              width: 440,
              padding: "12px 18px",
              border: `2px solid ${C.mintDark}`,
              borderRadius: 10,
              background: "#FFFFFF",
              color: C.pageInk,
              fontFamily: UI,
              fontSize: 21,
              lineHeight: 1.45,
              zIndex: 30,
              opacity: popOpacity,
              boxShadow: "0 10px 28px rgba(15, 23, 42, 0.18)",
            }}
            dangerouslySetInnerHTML={{ __html: pts.pop }}
          />
        )}
        {chip && within(f, [H_MOVE, H_CLOSE]) && <CursorIcon x={curX} y={curY} press={press} />}
      </div>
    </div>
  );
};

// ============================================================================
// Beat 4: Distortions announced (marked in the chip, named on stderr)
// ============================================================================

const DistortBeat: React.FC<{ frame: number }> = ({ frame }) => {
  const f = frame - B.distort[0];
  const dur = B.distort[1] - B.distort[0];
  const fadeIn = ramp(f, 0, 2);
  const fadeOut = 1 - ramp(f, dur - 3, dur);
  const markIn = ramp(f, 4, 9);
  const stderrIn = ramp(f, 12, 17);
  const exitIn = ramp(f, 20, 24);

  const chipText = assets.distortion.dist_compact_text;
  const cut = chipText.indexOf("→");
  const chipMain = chipText.slice(0, cut);
  const chipTail = chipText.slice(cut);

  const strict = assets.render_strict;
  const warning = strict.stderr;
  const key = assets.distortion.warning.split(" so ")[0];
  const k = warning.indexOf(key);
  const prefix = "mintchip: warning:";

  const label = (text: string) => (
    <div
      style={{
        color: C.amber,
        fontFamily: SANS,
        fontSize: 22,
        fontWeight: 700,
        opacity: markIn,
        textAlign: "right",
        lineHeight: 1.25,
      }}
    >
      {text}
    </div>
  );

  return (
    <div
      style={{
        position: "absolute",
        left: WIN.x,
        top: WIN.y,
        width: WIN.w,
        height: WIN.h,
        display: "flex",
        flexDirection: "column",
        gap: 16,
        opacity: fadeIn * fadeOut,
      }}
    >
      {/* Marked inside the chip: text and SVG */}
      <div style={{ display: "flex", gap: 16 }}>
        <div
          style={{
            flex: 1.25,
            background: C.term,
            border: `1.5px solid ${C.line}`,
            borderRadius: 14,
            padding: "20px 26px",
            display: "flex",
            flexDirection: "column",
            gap: 14,
          }}
        >
          <div style={{ fontFamily: MONO, fontSize: 18, color: C.muted }}>text · ANSI · Markdown</div>
          <div style={{ fontFamily: MONO, fontSize: 34, color: C.ink, whiteSpace: "nowrap" }}>
            {chipMain}
            <span
              style={{
                color: C.amber,
                fontWeight: 800,
                borderRadius: 6,
                padding: "0 4px",
                background: `rgba(246, 185, 65, ${0.2 * markIn})`,
                boxShadow: `0 0 0 ${2.5 * markIn}px ${C.amber}`,
              }}
            >
              {chipTail}
            </span>
          </div>
          {label("the clipped value is printed past the bracket")}
        </div>
        <div
          className="mc-page"
          data-mc-scheme="dark"
          style={{
            flex: 1,
            background: C.darkPage,
            border: `1.5px solid ${C.line}`,
            borderRadius: 14,
            padding: "20px 26px",
            display: "flex",
            flexDirection: "column",
            gap: 10,
          }}
        >
          <style>{assets.css}</style>
          <div style={{ fontFamily: MONO, fontSize: 18, color: C.muted }}>HTML · SVG</div>
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 14,
              fontSize: 40,
              color: C.darkInk,
              fontFamily: UI,
              fontVariantNumeric: "tabular-nums",
              whiteSpace: "nowrap",
            }}
          >
            <span>{chipMain.split(" [")[0]}</span>
            <span style={{ position: "relative", display: "inline-flex" }}>
              <Html html={assets.distortion.dist_svg} />
              <span
                style={{
                  position: "absolute",
                  right: -8,
                  top: -6,
                  width: 30,
                  height: 46,
                  borderRadius: 8,
                  border: `3px solid ${C.amber}`,
                  opacity: markIn,
                }}
              />
            </span>
          </div>
          {label("a chevron marks the edge")}
        </div>
      </div>

      {/* Named on stderr */}
      <div
        style={{
          flex: 1,
          background: C.term,
          border: `1.5px solid ${C.amber}`,
          borderRadius: 14,
          overflow: "hidden",
          fontFamily: MONO,
          display: "flex",
          flexDirection: "column",
        }}
      >
        <div
          style={{
            height: WIN.bar,
            padding: "0 16px",
            background: "#1B1A1F",
            borderBottom: `1px solid #3A3222`,
            display: "flex",
            alignItems: "center",
            gap: 8,
          }}
        >
          <Dots />
          <span style={{ marginLeft: 8, fontFamily: SANS, fontSize: 16, color: C.muted }}>
            zsh — parser-bench
          </span>
        </div>
        <div style={{ padding: "14px 26px", fontSize: 21, lineHeight: 1.45 }}>
          <Prompt cmd={strict.cmd} />
          <div style={{ color: C.dim, whiteSpace: "pre-wrap", marginTop: 2, fontSize: 20 }}>
            {strict.stdout}
          </div>
          <div
            style={{
              marginTop: 10,
              whiteSpace: "pre-wrap",
              fontSize: 26,
              lineHeight: 1.45,
              opacity: stderrIn,
              transform: `translateY(${(1 - stderrIn) * 8}px)`,
            }}
          >
            {k >= 0 ? (
              <>
                <span style={{ color: C.amber, fontWeight: 700 }}>{prefix}</span>
                <span style={{ color: C.muted }}>{warning.slice(prefix.length, k)}</span>
                <span
                  style={{
                    background: "#4A3510",
                    color: "#FDE68A",
                    fontWeight: 700,
                    borderRadius: 4,
                    boxShadow: "0 0 0 3px #4A3510",
                  }}
                >
                  {key}
                </span>
                <span style={{ color: C.ink }}>{warning.slice(k + key.length)}</span>
              </>
            ) : (
              warning
            )}
          </div>
          <div
            style={{
              marginTop: 12,
              display: "flex",
              justifyContent: "space-between",
              opacity: exitIn,
              fontFamily: SANS,
              fontSize: 22,
              fontWeight: 700,
            }}
          >
            <span style={{ color: C.muted }}>
              stdout: the report · stderr: the warning
            </span>
            <span style={{ color: C.red }}>--strict → exit {strict.exit}</span>
          </div>
        </div>
      </div>
    </div>
  );
};

// ============================================================================
// Beat 5: End card
// ============================================================================

const EndCard: React.FC<{ frame: number }> = ({ frame }) => {
  const f = frame - B.end[0];
  const fadeIn = ramp(f, 0, 5);
  const chipsIn = ramp(f, 3, 8);
  const ctaIn = ramp(f, 6, 11);
  const chips = assets.end_chips as { kind: string; html: string }[];

  return (
    <AbsoluteFill
      style={{
        background: C.bg,
        alignItems: "center",
        justifyContent: "center",
        fontFamily: SANS,
        opacity: fadeIn,
      }}
    >
      <style>{assets.css}</style>
      <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 22 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
          <div style={{ width: 34, height: 34, borderRadius: 9, background: C.mint }} />
          <span
            style={{
              fontFamily: MONO,
              fontSize: 72,
              fontWeight: 800,
              color: C.ink,
              letterSpacing: -1.5,
              lineHeight: 1,
            }}
          >
            mintchip
          </span>
        </div>
        <div style={{ fontSize: 36, fontWeight: 750, color: C.mint, letterSpacing: -0.5 }}>
          One command. Every surface.
        </div>
        <div style={{ fontSize: 24, color: C.muted, textAlign: "center", lineHeight: 1.45 }}>
          <span style={{ color: C.ink, fontWeight: 650 }}>
            {assets.chip_count} word-sized chips
          </span>{" "}
          and shared-scale tables · zero dependencies
          <br />
          text · ANSI · Markdown · HTML · SVG
        </div>
        <div
          className="mc-page"
          data-mc-scheme="dark"
          style={{
            display: "flex",
            gap: 14,
            background: "transparent",
            opacity: chipsIn,
            transform: `translateY(${(1 - chipsIn) * 10}px)`,
            marginTop: 4,
          }}
        >
          {chips.map((c) => (
            <div
              key={c.kind}
              style={{
                padding: "12px 18px",
                borderRadius: 12,
                background: C.darkPage,
                border: `1.5px solid ${C.line}`,
                color: C.darkInk,
                fontFamily: UI,
                fontSize: 24,
                display: "flex",
                flexDirection: "column",
                alignItems: "flex-start",
                gap: 4,
              }}
            >
              <span style={{ fontFamily: MONO, fontSize: 17, fontWeight: 700, color: C.mint }}>
                {c.kind}
              </span>
              <Html html={c.html} />
            </div>
          ))}
        </div>
        <div
          style={{
            marginTop: 8,
            opacity: ctaIn,
            transform: `translateY(${(1 - ctaIn) * 8}px)`,
            background: C.term,
            border: `2px solid ${C.mint}`,
            borderRadius: 12,
            padding: "14px 34px",
            fontFamily: MONO,
            fontSize: 30,
            fontWeight: 700,
            color: C.ink,
          }}
        >
          <span style={{ color: C.mint }}>$ </span>uvx mintchip guide
        </div>
        <div style={{ opacity: ctaIn, fontSize: 21, color: C.dim }}>
          Need full charts? Pairs with{" "}
          <span style={{ fontFamily: MONO, color: C.muted, fontWeight: 700 }}>mintfig</span>.
        </div>
      </div>
    </AbsoluteFill>
  );
};

// ============================================================================
// Root
// ============================================================================

export const MintchipOpener: React.FC = () => {
  const frame = useCurrentFrame();
  const isEnd = frame >= B.end[0];
  return (
    <AbsoluteFill style={{ background: C.bg }}>
      {!isEnd && <CaptionRow frame={frame} />}
      {within(frame, B.wall) && <WallBeat frame={frame} />}
      {within(frame, B.term) && <TermBeat frame={frame} />}
      {within(frame, B.html) && <HtmlBeat frame={frame} />}
      {within(frame, B.distort) && <DistortBeat frame={frame} />}
      {isEnd && <EndCard frame={frame} />}
    </AbsoluteFill>
  );
};

export const MintchipOpenerRoot: React.FC = () => (
  <Composition
    id="MintchipOpener"
    component={MintchipOpener}
    width={WIDTH}
    height={HEIGHT}
    fps={FPS}
    durationInFrames={DURATION}
  />
);

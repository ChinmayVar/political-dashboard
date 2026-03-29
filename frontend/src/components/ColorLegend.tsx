import { scoreToColor } from "../utils/colorScale";

const GRADE_TICKS = [
  { score: 0,  label: "F" },
  { score: 1,  label: "D" },
  { score: 15, label: "C" },
  { score: 28, label: "B" },
  { score: 40, label: "A" },
  { score: 50, label: "A+" },
];

// Build gradient stops from score 0 to 50
const GRADIENT_STOPS = Array.from({ length: 11 }, (_, i) => {
  const score = i * 5;
  return `${scoreToColor(score)} ${i * 10}%`;
}).join(", ");

export function ColorLegend() {
  return (
    <div className="mt-4 px-2">
      <div className="flex items-center justify-between text-xs text-gray-400 mb-1">
        <span>Low alignment</span>
        <span>High alignment</span>
      </div>
      <div
        className="h-4 rounded"
        style={{ background: `linear-gradient(to right, ${GRADIENT_STOPS})` }}
      />
      <div className="relative flex justify-between mt-1">
        {GRADE_TICKS.map(({ score, label }) => {
          const pct = (score / 50) * 100;
          return (
            <div
              key={label}
              className="absolute flex flex-col items-center"
              style={{ left: `${pct}%`, transform: "translateX(-50%)" }}
            >
              <div className="w-px h-2 bg-gray-500" />
              <span className="text-xs text-gray-400 mt-0.5">{label}</span>
            </div>
          );
        })}
      </div>
      <div className="h-5" /> {/* spacer for tick labels */}
    </div>
  );
}

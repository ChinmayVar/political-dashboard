import { useState } from "react";
import { ComposableMap, Geographies, Geography } from "react-simple-maps";
import type { StateScore } from "../types";
import { FIPS_TO_STATE, STATE_NAMES, scoreToColor } from "../utils/colorScale";

const GEO_URL = "https://cdn.jsdelivr.net/npm/us-atlas@3/states-10m.json";

interface Tooltip {
  x: number;
  y: number;
  state: string;
  data: StateScore | null;
}

interface USMapProps {
  stateScores: StateScore[];
  selectedState: string | null;
  onStateClick: (stateCode: string) => void;
}

export function USMap({ stateScores, selectedState, onStateClick }: USMapProps) {
  const [tooltip, setTooltip] = useState<Tooltip | null>(null);

  const scoreByState = new Map<string, StateScore>();
  for (const s of stateScores) {
    scoreByState.set(s.state, s);
  }

  return (
    <div className="relative w-full">
      <ComposableMap
        projection="geoAlbersUsa"
        style={{ width: "100%", height: "auto" }}
      >
        <Geographies geography={GEO_URL}>
          {({ geographies }) =>
            geographies.map((geo) => {
              const fips = geo.id as string;
              const stateCode = FIPS_TO_STATE[fips];
              const data = stateCode ? scoreByState.get(stateCode) : undefined;
              const fill = data ? scoreToColor(data.avg_score) : scoreToColor(null);
              const isSelected = stateCode === selectedState;

              return (
                <Geography
                  key={geo.rsmKey}
                  geography={geo}
                  fill={fill}
                  stroke={isSelected ? "#3b82f6" : "#1f2937"}
                  strokeWidth={isSelected ? 2 : 0.5}
                  style={{
                    default: {
                      outline: "none",
                    },
                    hover: {
                      outline: "none",
                      fill: fill,
                      opacity: 0.8,
                    },
                    pressed: {
                      outline: "none",
                    },
                  }}
                  className="cursor-pointer"
                  onMouseEnter={(e) => {
                    if (!stateCode) return;
                    setTooltip({
                      x: e.clientX,
                      y: e.clientY,
                      state: stateCode,
                      data: data ?? null,
                    });
                  }}
                  onMouseMove={(e) => {
                    if (!stateCode) return;
                    setTooltip((prev) =>
                      prev ? { ...prev, x: e.clientX, y: e.clientY } : null
                    );
                  }}
                  onMouseLeave={() => setTooltip(null)}
                  onClick={() => {
                    if (stateCode) onStateClick(stateCode);
                  }}
                />
              );
            })
          }
        </Geographies>
      </ComposableMap>

      {tooltip && (
        <div
          className="fixed z-50 pointer-events-none bg-gray-900 border border-gray-600 rounded-lg px-3 py-2 text-sm shadow-xl"
          style={{ left: tooltip.x + 12, top: tooltip.y - 40 }}
        >
          <div className="font-semibold text-white">
            {STATE_NAMES[tooltip.state] ?? tooltip.state}
          </div>
          {tooltip.data ? (
            <>
              <div className="text-gray-300">
                Avg score:{" "}
                <span className="text-white font-medium">
                  {tooltip.data.avg_score !== null
                    ? tooltip.data.avg_score.toFixed(1)
                    : "N/A"}
                </span>
              </div>
              <div className="text-gray-300">
                Members:{" "}
                <span className="text-white font-medium">
                  {tooltip.data.member_count}
                </span>
              </div>
              {tooltip.data.top_grade && (
                <div className="text-gray-300">
                  Top grade:{" "}
                  <span className="text-white font-medium">
                    {tooltip.data.top_grade}
                  </span>
                </div>
              )}
            </>
          ) : (
            <div className="text-gray-400">No data</div>
          )}
        </div>
      )}
    </div>
  );
}

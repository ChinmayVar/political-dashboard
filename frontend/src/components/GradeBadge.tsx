interface GradeBadgeProps {
  grade: string;
  disqualified?: boolean;
  size?: "sm" | "md" | "lg";
}

const gradeColors: Record<string, string> = {
  "A+": "bg-emerald-600 text-white",
  "A": "bg-emerald-500 text-white",
  "B": "bg-green-500 text-white",
  "C": "bg-yellow-500 text-white",
  "D": "bg-orange-500 text-white",
  "F": "bg-red-600 text-white",
};

const sizeClasses = {
  sm: "text-xs px-1.5 py-0.5 rounded",
  md: "text-sm px-2 py-1 rounded-md font-semibold",
  lg: "text-lg px-3 py-1.5 rounded-lg font-bold",
};

export function GradeBadge({ grade, disqualified = false, size = "md" }: GradeBadgeProps) {
  const colorClass = gradeColors[grade] ?? "bg-gray-400 text-white";
  const ringClass = disqualified ? "ring-1 ring-amber-300/50 ring-inset" : "";
  return (
    <span className={`inline-flex items-center gap-1 ${colorClass} ${ringClass} ${sizeClasses[size]}`}>
      {grade}
    </span>
  );
}

import { useEffect, useMemo, useState } from "react";
import { buildMemberPhotoCandidates } from "../utils/memberPhoto";

interface MemberPhotoProps {
  memberId: string;
  firstName: string;
  lastName: string;
  photoUrl?: string | null;
  photoUrlCandidates?: string[];
  className?: string;
  fallbackClassName?: string;
}

export function MemberPhoto({
  memberId,
  firstName,
  lastName,
  photoUrl,
  photoUrlCandidates = [],
  className = "w-16 h-16 rounded-full object-cover bg-gray-700 shrink-0",
  fallbackClassName = "w-16 h-16 rounded-full bg-gray-700 flex items-center justify-center text-xl text-gray-400 shrink-0",
}: MemberPhotoProps) {
  const candidates = useMemo(
    () => buildMemberPhotoCandidates(memberId, photoUrl, photoUrlCandidates),
    [memberId, photoUrl, photoUrlCandidates],
  );
  const [candidateIndex, setCandidateIndex] = useState(0);
  const name = `${firstName} ${lastName}`;
  const initials = `${firstName[0] ?? ""}${lastName[0] ?? ""}`.toUpperCase();

  useEffect(() => {
    setCandidateIndex(0);
  }, [memberId, photoUrl, photoUrlCandidates]);

  const currentSrc = candidates[candidateIndex];
  if (!currentSrc) {
    return <div className={fallbackClassName} aria-label={`${name} placeholder avatar`}>{initials}</div>;
  }

  return (
    <img
      src={currentSrc}
      alt={name}
      className={className}
      onError={() => setCandidateIndex((index) => index + 1)}
    />
  );
}

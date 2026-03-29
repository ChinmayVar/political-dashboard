const PHOTO_MIRRORS = [
  "https://unitedstates.github.io/images/congress/225x275",
  "https://raw.githubusercontent.com/unitedstates/images/gh-pages/congress/225x275",
];

export function buildMemberPhotoCandidates(
  memberId: string,
  photoUrl?: string | null,
  photoUrlCandidates: string[] = [],
): string[] {
  const candidates = new Set<string>();
  const trimmed = photoUrl?.trim();

  for (const candidate of photoUrlCandidates) {
    const normalized = candidate?.trim();
    if (normalized) {
      candidates.add(normalized);
    }
  }

  if (trimmed && !trimmed.includes("congress.gov/img/member")) {
    candidates.add(trimmed);
  }

  for (const host of PHOTO_MIRRORS) {
    candidates.add(`${host}/${memberId}.jpg`);
  }

  if (trimmed && trimmed.includes("congress.gov/img/member")) {
    candidates.add(trimmed);
  }

  return Array.from(candidates);
}

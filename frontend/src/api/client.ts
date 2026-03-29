import axios from "axios";
import type {
  DashboardStats,
  MapData,
  MemberDetail,
  Policy,
  RankingsResponse,
} from "../types";

const api = axios.create({
  baseURL: "http://127.0.0.1:8001",
  timeout: 10000,
});

async function apiFetch<T>(path: string): Promise<T> {
  try {
    const response = await api.get<T>(path);
    return response.data;
  } catch (error) {
    if (axios.isAxiosError(error)) {
      throw new Error(String(error.response?.data?.detail ?? error.message));
    }
    throw error;
  }
}

export interface MembersParams {
  chamber?: "house" | "senate";
  state?: string;
  grade?: string;
  disqualified?: boolean;
  search?: string;
  sort?: "score" | "name" | "state";
  page?: number;
  page_size?: number;
}

function toQueryString(params: Record<string, unknown>): string {
  const entries = Object.entries(params).filter(
    ([, value]) => value !== undefined && value !== null && value !== ""
  );
  if (!entries.length) {
    return "";
  }
  const search = new URLSearchParams();
  for (const [key, value] of entries) {
    search.set(key, String(value));
  }
  return `?${search.toString()}`;
}

export function getMembers(params: MembersParams = {}): Promise<RankingsResponse> {
  return apiFetch<RankingsResponse>(`/members${toQueryString(params as Record<string, unknown>)}`);
}

export function getMember(id: string): Promise<MemberDetail> {
  return apiFetch<MemberDetail>(`/members/${id}`);
}

export function getPolicies(): Promise<Policy[]> {
  return apiFetch<Policy[]>("/policies");
}

export function getMapData(chamber?: "house" | "senate"): Promise<MapData> {
  return apiFetch<MapData>(`/map${chamber ? `?chamber=${chamber}` : ""}`);
}

export function getStats(): Promise<DashboardStats> {
  return apiFetch<DashboardStats>("/stats");
}

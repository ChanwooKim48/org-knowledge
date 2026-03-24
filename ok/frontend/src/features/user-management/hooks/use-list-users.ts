import { useQuery } from "@tanstack/react-query";
import type { UserListResponse } from "../types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function fetchUsers(orgId: string, page: number, pageSize: number): Promise<UserListResponse> {
  const response = await fetch(
    `${API_URL}/api/v1/organizations/${orgId}/users?page=${page}&page_size=${pageSize}`,
    { credentials: "include" }
  );
  if (!response.ok) throw new Error("Failed to fetch users");
  return response.json();
}

export function useListUsers(orgId: string, page = 1, pageSize = 20) {
  return useQuery({
    queryKey: ["users", orgId, page, pageSize],
    queryFn: () => fetchUsers(orgId, page, pageSize),
    enabled: !!orgId,
  });
}

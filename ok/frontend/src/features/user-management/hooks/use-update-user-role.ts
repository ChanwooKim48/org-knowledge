import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { User, UpdateUserRoleRequest } from "../types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function updateUserRole(orgId: string, userId: string, data: UpdateUserRoleRequest): Promise<User> {
  const response = await fetch(`${API_URL}/api/v1/organizations/${orgId}/users/${userId}/role`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(data),
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: "Failed to update role" }));
    throw new Error(error.detail || "Failed to update role");
  }
  return response.json();
}

export function useUpdateUserRole(orgId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ({ userId, role }: { userId: string; role: string }) =>
      updateUserRole(orgId, userId, { role }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["users", orgId] });
    },
  });
}

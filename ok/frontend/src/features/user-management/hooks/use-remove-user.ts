import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { User } from "../types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function removeUser(orgId: string, userId: string): Promise<User> {
  const response = await fetch(`${API_URL}/api/v1/organizations/${orgId}/users/${userId}`, {
    method: "DELETE",
    credentials: "include",
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: "Failed to remove user" }));
    throw new Error(error.detail || "Failed to remove user");
  }
  return response.json();
}

export function useRemoveUser(orgId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (userId: string) => removeUser(orgId, userId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["users", orgId] });
    },
  });
}

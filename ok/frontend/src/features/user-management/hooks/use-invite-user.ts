import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { InviteUserRequest, Invitation } from "../types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function inviteUser(orgId: string, data: InviteUserRequest): Promise<Invitation> {
  const response = await fetch(`${API_URL}/api/v1/organizations/${orgId}/invitations`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(data),
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: "Failed to send invitation" }));
    throw new Error(error.detail || "Failed to send invitation");
  }
  return response.json();
}

export function useInviteUser(orgId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (data: InviteUserRequest) => inviteUser(orgId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["invitations", orgId] });
    },
  });
}

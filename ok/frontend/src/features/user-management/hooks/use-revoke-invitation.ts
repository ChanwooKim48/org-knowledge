import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { Invitation } from "../types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function revokeInvitation(orgId: string, invitationId: string): Promise<Invitation> {
  const response = await fetch(
    `${API_URL}/api/v1/organizations/${orgId}/invitations/${invitationId}/revoke`,
    {
      method: "POST",
      credentials: "include",
    }
  );
  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: "Failed to revoke invitation" }));
    throw new Error(error.detail || "Failed to revoke invitation");
  }
  return response.json();
}

export function useRevokeInvitation(orgId: string) {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (invitationId: string) => revokeInvitation(orgId, invitationId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["invitations", orgId] });
    },
  });
}

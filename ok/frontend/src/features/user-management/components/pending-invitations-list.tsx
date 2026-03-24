"use client";

import { useQuery } from "@tanstack/react-query";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useRevokeInvitation } from "../hooks/use-revoke-invitation";
import { toast } from "sonner";
import type { InvitationListResponse, Invitation } from "../types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface PendingInvitationsListProps {
  orgId: string;
}

export function PendingInvitationsList({ orgId }: PendingInvitationsListProps) {
  const { data, isLoading } = useQuery<InvitationListResponse>({
    queryKey: ["invitations", orgId],
    queryFn: async () => {
      const response = await fetch(
        `${API_URL}/api/v1/organizations/${orgId}/invitations`,
        { credentials: "include" }
      );
      if (!response.ok) throw new Error("Failed to fetch invitations");
      return response.json();
    },
    enabled: !!orgId,
  });

  const revokeMutation = useRevokeInvitation(orgId);

  const handleRevoke = async (invitationId: string, email: string) => {
    try {
      await revokeMutation.mutateAsync(invitationId);
      toast.success(`Invitation to ${email} revoked`);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Failed to revoke invitation");
    }
  };

  if (isLoading) return <div className="py-4 text-center text-muted-foreground">Loading invitations...</div>;

  const invitations = data?.items || [];

  if (invitations.length === 0) {
    return <p className="py-4 text-sm text-muted-foreground">No pending invitations</p>;
  }

  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Email</TableHead>
          <TableHead>Role</TableHead>
          <TableHead>Status</TableHead>
          <TableHead className="w-[100px]">Actions</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {invitations.map((inv: Invitation) => (
          <TableRow key={inv.id}>
            <TableCell>{inv.email_address}</TableCell>
            <TableCell>
              <Badge variant="outline">
                {inv.role === "org:admin" ? "Admin" : "Member"}
              </Badge>
            </TableCell>
            <TableCell>
              <Badge variant="secondary">{inv.status}</Badge>
            </TableCell>
            <TableCell>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => handleRevoke(inv.id, inv.email_address)}
                disabled={revokeMutation.isPending}
                className="text-destructive"
              >
                Revoke
              </Button>
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

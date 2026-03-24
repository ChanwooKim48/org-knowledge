"use client";

import { useSafeAuth as useAuth } from "@/lib/hooks/use-auth";
import { InviteUserDialog, UsersList, PendingInvitationsList } from "@/features/user-management";

export default function UsersPage() {
  const { orgId, orgRole } = useAuth();

  if (!orgId) {
    return (
      <div className="flex min-h-[400px] items-center justify-center">
        <p className="text-muted-foreground">No organization selected</p>
      </div>
    );
  }

  const isAdminOrOwner = orgRole === "org:admin" || orgRole !== "org:member";
  const currentRole = orgRole === "org:admin" ? "admin" : "member";

  return (
    <div className="mx-auto max-w-4xl space-y-8 p-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold">Team Members</h1>
          <p className="text-sm text-muted-foreground">
            Manage members of your organization
          </p>
        </div>
        {isAdminOrOwner && (
          <InviteUserDialog orgId={orgId} />
        )}
      </div>

      <section>
        <h2 className="mb-4 text-lg font-medium">Members</h2>
        <UsersList orgId={orgId} currentUserRole={currentRole} />
      </section>

      {isAdminOrOwner && (
        <section>
          <h2 className="mb-4 text-lg font-medium">Pending Invitations</h2>
          <PendingInvitationsList orgId={orgId} />
        </section>
      )}
    </div>
  );
}

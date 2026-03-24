"use client";

import { useState } from "react";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Button } from "@/components/ui/button";
import { useListUsers } from "../hooks/use-list-users";
import { useUpdateUserRole } from "../hooks/use-update-user-role";
import { useRemoveUser } from "../hooks/use-remove-user";
import { toast } from "sonner";
import type { User } from "../types";

interface UsersListProps {
  orgId: string;
  currentUserRole: string;
}

const roleBadgeVariant: Record<string, "default" | "secondary" | "outline"> = {
  owner: "default",
  admin: "secondary",
  member: "outline",
};

export function UsersList({ orgId, currentUserRole }: UsersListProps) {
  const [page, setPage] = useState(1);
  const { data, isLoading } = useListUsers(orgId, page);
  const updateRole = useUpdateUserRole(orgId);
  const removeUser = useRemoveUser(orgId);

  const isAdmin = currentUserRole === "admin" || currentUserRole === "owner";

  const handleRoleChange = async (userId: string, newRole: string) => {
    try {
      await updateRole.mutateAsync({ userId, role: newRole });
      toast.success("Role updated successfully");
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Failed to update role");
    }
  };

  const handleRemove = async (userId: string, userName: string) => {
    try {
      await removeUser.mutateAsync(userId);
      toast.success(`${userName || "User"} has been removed`);
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "Failed to remove user");
    }
  };

  if (isLoading) return <div className="py-8 text-center text-muted-foreground">Loading users...</div>;

  const users = data?.items || [];
  const total = data?.total || 0;
  const totalPages = Math.ceil(total / 20);

  return (
    <div>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Name</TableHead>
            <TableHead>Email</TableHead>
            <TableHead>Role</TableHead>
            <TableHead>Status</TableHead>
            {isAdmin && <TableHead className="w-[80px]">Actions</TableHead>}
          </TableRow>
        </TableHeader>
        <TableBody>
          {users.map((user: User) => (
            <TableRow key={user.id}>
              <TableCell>{user.display_name || "—"}</TableCell>
              <TableCell>{user.email}</TableCell>
              <TableCell>
                <Badge variant={roleBadgeVariant[user.role] || "outline"}>
                  {user.role}
                </Badge>
              </TableCell>
              <TableCell>
                <Badge variant={user.status === "active" ? "outline" : "secondary"}>
                  {user.status}
                </Badge>
              </TableCell>
              {isAdmin && (
                <TableCell>
                  {user.role !== "owner" && (
                    <DropdownMenu>
                      <DropdownMenuTrigger render={<Button variant="ghost" size="icon-xs" />}>
                        ...
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end">
                        {user.role === "member" && (
                          <DropdownMenuItem onClick={() => handleRoleChange(user.id, "admin")}>
                            Promote to Admin
                          </DropdownMenuItem>
                        )}
                        {user.role === "admin" && (
                          <DropdownMenuItem onClick={() => handleRoleChange(user.id, "member")}>
                            Demote to Member
                          </DropdownMenuItem>
                        )}
                        <DropdownMenuItem
                          onClick={() => handleRemove(user.id, user.display_name || user.email)}
                          className="text-destructive"
                        >
                          Remove from Organization
                        </DropdownMenuItem>
                      </DropdownMenuContent>
                    </DropdownMenu>
                  )}
                </TableCell>
              )}
            </TableRow>
          ))}
          {users.length === 0 && (
            <TableRow>
              <TableCell colSpan={isAdmin ? 5 : 4} className="text-center text-muted-foreground py-8">
                No users found
              </TableCell>
            </TableRow>
          )}
        </TableBody>
      </Table>

      {totalPages > 1 && (
        <div className="flex items-center justify-between px-2 py-4">
          <span className="text-sm text-muted-foreground">
            Page {page} of {totalPages} ({total} users)
          </span>
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              disabled={page <= 1}
            >
              Previous
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              disabled={page >= totalPages}
            >
              Next
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}

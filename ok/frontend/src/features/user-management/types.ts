export interface User {
  id: string;
  org_id: string;
  email: string;
  display_name: string | null;
  role: "owner" | "admin" | "member";
  status: "active" | "invited" | "deactivated";
  created_at: string;
  updated_at: string;
}

export interface UserListResponse {
  items: User[];
  total: number;
  page: number;
  page_size: number;
}

export interface Invitation {
  id: string;
  email_address: string;
  role: string;
  status: string;
  created_at: number;
}

export interface InvitationListResponse {
  items: Invitation[];
  total: number;
}

export interface InviteUserRequest {
  email_address: string;
  role: string;
}

export interface UpdateUserRoleRequest {
  role: string;
}

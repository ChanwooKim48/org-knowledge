"use client";

import { createContext, useContext } from "react";

interface DevAuthContext {
  isLoaded: boolean;
  isSignedIn: boolean;
  userId: string | null;
  orgId: string | null;
  orgRole: string | null;
  getToken: () => Promise<string | null>;
}

const DevAuth = createContext<DevAuthContext>({
  isLoaded: true,
  isSignedIn: true,
  userId: "dev_user_001",
  orgId: "dev_org_001",
  orgRole: "org:admin",
  getToken: async () => null,
});

export function DevAuthProvider({ children }: { children: React.ReactNode }) {
  return (
    <DevAuth.Provider
      value={{
        isLoaded: true,
        isSignedIn: true,
        userId: "dev_user_001",
        orgId: "dev_org_001",
        orgRole: "org:admin",
        getToken: async () => null,
      }}
    >
      {children}
    </DevAuth.Provider>
  );
}

export function useDevAuth() {
  return useContext(DevAuth);
}

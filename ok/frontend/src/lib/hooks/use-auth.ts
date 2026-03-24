"use client";

import { useDevAuth } from "@/lib/providers/dev-auth-provider";

/**
 * In dev mode without Clerk, returns mock auth from DevAuthProvider.
 * In production with Clerk, this file is not used — components import from @clerk/nextjs directly.
 *
 * Usage: Replace `import { useAuth } from "@clerk/nextjs"` with
 *        `import { useSafeAuth as useAuth } from "@/lib/hooks/use-auth"`
 */
export function useSafeAuth() {
  return useDevAuth();
}

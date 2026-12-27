"use client";

import { useEffect, useState } from "react";

import type { SessionUser } from "@/lib/auth";

export function useSessionUser() {
  const [user, setUser] = useState<SessionUser | null>(null);
  useEffect(() => {
    let active = true;
    fetch("/api/auth/session")
      .then((response) => response.json())
      .then((data) => {
        if (active && data.authenticated) setUser(data.user as SessionUser);
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, []);
  return user;
}

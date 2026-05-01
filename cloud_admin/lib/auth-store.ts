"use client";

import { create } from "zustand";
import type { AuthPayload } from "@/lib/api";

interface AuthState {
  auth: AuthPayload | null;
  setAuth(auth: AuthPayload): void;
  clearAuth(): void;
}

export const useAuthStore = create<AuthState>((set) => ({
  auth: null,
  setAuth: (auth) => set({ auth }),
  clearAuth: () => set({ auth: null }),
}));

import { createContext, useContext } from "react";

export const AuthContext = createContext(null);

// user:        { id, email } or null when signed out
// ready:       false until we know whether someone is signed in
// openSignIn:  opens the sign-in / sign-up window; resolves true once signed in, false if closed
// download:    downloads a report, asking the visitor to sign in first if needed
// logout:      signs out
export function useAuth() {
  return useContext(AuthContext);
}

import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { adminMe } from "../lib/api";

/**
 * A completely invisible admin access trigger. The public site does NOT
 * expose a "Staff Login" link anywhere. Instead:
 *   - Signed-in admins press Alt+Shift+A on any public page to jump straight
 *     to the admin dashboard.
 *   - Anyone else (i.e., not already signed in) is silently ignored.
 *
 * This keeps the admin surface hidden from casual visitors and search
 * engines while still giving staff a fast keyboard shortcut once they know
 * the code.
 */
const AdminAccessHotkey = () => {
  const [signedIn, setSignedIn] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    let alive = true;
    adminMe().then(() => alive && setSignedIn(true)).catch(() => alive && setSignedIn(false));
    return () => { alive = false; };
  }, []);

  useEffect(() => {
    const onKey = (e) => {
      // Alt+Shift+A anywhere on the public site → admin dashboard
      if (e.altKey && e.shiftKey && (e.key === "A" || e.key === "a")) {
        e.preventDefault();
        navigate(signedIn ? "/admin" : "/admin/login");
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [navigate, signedIn]);

  return null;
};

export default AdminAccessHotkey;

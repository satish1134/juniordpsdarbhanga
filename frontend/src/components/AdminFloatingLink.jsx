import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Palette } from "lucide-react";
import { adminMe } from "../lib/api";

// A discreet floating pill on public pages that appears only for signed-in admins,
// linking straight to the content editor.
const AdminFloatingLink = () => {
  const [signedIn, setSignedIn] = useState(false);

  useEffect(() => {
    let alive = true;
    adminMe()
      .then(() => { if (alive) setSignedIn(true); })
      .catch(() => { if (alive) setSignedIn(false); });
    return () => { alive = false; };
  }, []);

  if (!signedIn) return null;

  return (
    <Link
      to="/admin"
      className="fixed bottom-8 left-8 z-50 group flex items-center gap-2 rounded-full bg-[#0a3d29] hover:bg-[#c99f3b] hover:text-[#0a3d29] text-[#fff9e6] pl-3 pr-5 py-2.5 shadow-2xl shadow-[#0a3d29]/40 transition-all"
      title="Edit site content"
    >
      <span className="w-8 h-8 rounded-full bg-[#c99f3b] group-hover:bg-[#0a3d29] text-[#0a3d29] group-hover:text-[#c99f3b] flex items-center justify-center transition-colors">
        <Palette className="w-4 h-4" />
      </span>
      <span className="text-[13px] font-semibold tracking-wide">Edit Site</span>
    </Link>
  );
};

export default AdminFloatingLink;

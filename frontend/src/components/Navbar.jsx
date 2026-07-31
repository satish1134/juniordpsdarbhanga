import React, { useEffect, useState } from "react";
import { Menu, X, Phone, Mail, MapPin, GraduationCap } from "lucide-react";
import { navLinks, schoolInfo } from "../mock";
import { Button } from "./ui/button";

const Navbar = ({ onEnquiry }) => {
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState("#home");

  useEffect(() => {
    const onScroll = () => {
      setScrolled(window.scrollY > 30);
      const sections = navLinks.map((n) => n.href.replace("#", ""));
      for (const id of sections) {
        const el = document.getElementById(id);
        if (el) {
          const rect = el.getBoundingClientRect();
          if (rect.top <= 120 && rect.bottom >= 120) {
            setActive("#" + id);
            break;
          }
        }
      }
    };
    window.addEventListener("scroll", onScroll);
    onScroll();
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <>
      {/* Top strip */}
      <div className="hidden md:block bg-[#0a5f3d] text-[#fff9e6] text-[13px]">
        <div className="max-w-7xl mx-auto px-6 py-2 flex items-center justify-between">
          <div className="flex items-center gap-6">
            <span className="flex items-center gap-2"><Phone className="w-3.5 h-3.5" /> {schoolInfo.phone}</span>
            <span className="flex items-center gap-2"><Mail className="w-3.5 h-3.5" /> {schoolInfo.email}</span>
          </div>
          <div className="flex items-center gap-2">
            <MapPin className="w-3.5 h-3.5" />
            <span className="opacity-90">{schoolInfo.address}</span>
          </div>
        </div>
      </div>

      <header
        className={`sticky top-0 z-50 transition-all duration-500 ${
          scrolled
            ? "bg-[#fbfaf6]/95 backdrop-blur-md shadow-[0_10px_30px_-20px_rgba(10,95,61,0.35)]"
            : "bg-[#fbfaf6]/60 backdrop-blur"
        }`}
      >
        <div className="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between">
          <a href="#home" className="flex items-center gap-3">
            <div className="relative">
              <div className="w-11 h-11 rounded-xl bg-[#0a5f3d] flex items-center justify-center shadow-lg shadow-[#0a5f3d]/20">
                <GraduationCap className="w-6 h-6 text-[#fff9e6]" />
              </div>
              <span className="absolute -bottom-1 -right-1 w-4 h-4 rounded-full bg-[#c99f3b] border-2 border-[#fbfaf6]"></span>
            </div>
            <div className="leading-tight">
              <div className="font-display text-[19px] font-bold text-[#0a3d29]">Junior DPS</div>
              <div className="text-[11px] tracking-[0.22em] uppercase text-[#0a5f3d]/70">Darbhanga</div>
            </div>
          </a>

          <nav className="hidden lg:flex items-center gap-9">
            {navLinks.map((l) => (
              <a
                key={l.href}
                href={l.href}
                className={`nav-underline text-[14px] font-medium tracking-wide text-[#1c2a24] hover:text-[#0a5f3d] ${
                  active === l.href ? "active text-[#0a5f3d]" : ""
                }`}
              >
                {l.label}
              </a>
            ))}
          </nav>

          <div className="hidden md:block">
            <Button
              onClick={onEnquiry}
              className="bg-[#0a5f3d] hover:bg-[#084a30] text-[#fff9e6] rounded-full px-6 h-11 font-semibold shadow-lg shadow-[#0a5f3d]/20"
            >
              Apply for Admission
            </Button>
          </div>

          <button
            className="lg:hidden p-2 rounded-lg text-[#0a3d29]"
            onClick={() => setOpen((v) => !v)}
            aria-label="Menu"
          >
            {open ? <X className="w-6 h-6" /> : <Menu className="w-6 h-6" />}
          </button>
        </div>

        {open && (
          <div className="lg:hidden bg-[#fbfaf6] border-t border-[#0a5f3d]/10">
            <div className="px-6 py-4 flex flex-col gap-1">
              {navLinks.map((l) => (
                <a
                  key={l.href}
                  href={l.href}
                  onClick={() => setOpen(false)}
                  className="py-3 border-b border-[#0a5f3d]/5 text-[#1c2a24] font-medium"
                >
                  {l.label}
                </a>
              ))}
              <Button
                onClick={() => { setOpen(false); onEnquiry(); }}
                className="mt-4 bg-[#0a5f3d] hover:bg-[#084a30] text-[#fff9e6] rounded-full h-11 font-semibold"
              >
                Apply for Admission
              </Button>
            </div>
          </div>
        )}
      </header>
    </>
  );
};

export default Navbar;

import React from "react";

// Simple marquee band under hero showing affiliations / tags
const bits = [
  "CBSE Affiliated",
  "Nursery – Class X",
  "Air-Conditioned Campus",
  "24×7 CCTV Surveillance",
  "GPS-Tracked Transport",
  "Career Counselling from Class V",
  "STEM & Robotics Program",
  "Music • Art • Sports",
];

const MarqueeBand = () => {
  return (
    <div className="bg-[#0a3d29] text-[#fff9e6] py-4 border-y border-[#0a5f3d]/40 overflow-hidden">
      <div className="marquee-track flex whitespace-nowrap gap-14 will-change-transform">
        {[...bits, ...bits, ...bits].map((b, i) => (
          <span key={i} className="flex items-center gap-14 font-display text-lg md:text-xl italic">
            <span>{b}</span>
            <span className="w-1.5 h-1.5 rounded-full bg-[#c99f3b]" />
          </span>
        ))}
      </div>
    </div>
  );
};

export default MarqueeBand;

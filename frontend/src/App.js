import React, { useState, useEffect } from "react";
import "./App.css";
import Navbar from "./components/Navbar";
import Hero from "./components/Hero";
import MarqueeBand from "./components/MarqueeBand";
import About from "./components/About";
import Academics from "./components/Academics";
import Facilities from "./components/Facilities";
import Gallery from "./components/Gallery";
import NewsTestimonials from "./components/NewsTestimonials";
import Admissions from "./components/Admissions";
import Contact from "./components/Contact";
import Footer from "./components/Footer";
import { Toaster } from "./components/ui/toaster";
import { ArrowUp } from "lucide-react";

function App() {
  const [showTop, setShowTop] = useState(false);

  useEffect(() => {
    const onScroll = () => setShowTop(window.scrollY > 600);
    window.addEventListener("scroll", onScroll);
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const scrollToEnquiry = () => {
    const el = document.getElementById("enquiry-form");
    if (el) el.scrollIntoView({ behavior: "smooth", block: "center" });
    else document.getElementById("contact")?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <div className="App">
      <Navbar onEnquiry={scrollToEnquiry} />
      <Hero onEnquiry={scrollToEnquiry} />
      <MarqueeBand />
      <About />
      <Academics />
      <Facilities />
      <Gallery />
      <NewsTestimonials />
      <Admissions onEnquiry={scrollToEnquiry} />
      <Contact />
      <Footer />

      {showTop && (
        <button
          onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
          className="fixed bottom-8 right-8 z-50 w-12 h-12 rounded-full bg-[#0a5f3d] hover:bg-[#084a30] text-[#fff9e6] flex items-center justify-center shadow-2xl shadow-[#0a3d29]/40 transition-all"
          aria-label="Back to top"
        >
          <ArrowUp className="w-5 h-5" />
        </button>
      )}

      <Toaster />
    </div>
  );
}

export default App;

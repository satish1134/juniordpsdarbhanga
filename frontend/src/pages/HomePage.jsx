import React from "react";
import Hero from "../components/Hero";
import MarqueeBand from "../components/MarqueeBand";
import About from "../components/About";
import Academics from "../components/Academics";
import Facilities from "../components/Facilities";
import Gallery from "../components/Gallery";
import NewsTestimonials from "../components/NewsTestimonials";
import MobileAppSection from "../components/MobileAppSection";
import Admissions from "../components/Admissions";
import Contact from "../components/Contact";

const HomePage = ({ onEnquiry }) => {
  return (
    <>
      <Hero onEnquiry={onEnquiry} />
      <MarqueeBand />
      <About />
      <Academics />
      <Facilities />
      <Gallery />
      <NewsTestimonials />
      <MobileAppSection />
      <Admissions onEnquiry={onEnquiry} />
      <Contact />
    </>
  );
};

export default HomePage;

export const ROLE_SUGGESTIONS: string[] = [
  // Software & Web Engineering
  "Software Engineer",
  "Frontend Engineer",
  "Backend Engineer",
  "Full Stack Engineer",
  "Software Developer",
  "Web Developer",
  "Mobile App Developer",
  "Android Developer",
  "iOS Developer",
  "React Developer",
  "Next.js Developer",
  "Python Developer",
  "Java Developer",
  "Node.js Developer",
  "Systems Engineer",
  "Platform Engineer",
  "API Engineer",
  // AI, ML & Data
  "AI/ML Engineer",
  "Machine Learning Engineer",
  "Data Scientist",
  "Data Analyst",
  "Data Engineer",
  "Analytics Engineer",
  "Business Intelligence Analyst",
  "NLP Engineer",
  "Computer Vision Engineer",
  "LLM / Prompt Engineer",
  "Research Scientist",
  // Design & Creative
  "Product Designer",
  "UI/UX Designer",
  "UX Researcher",
  "UI Developer",
  "Visual Designer",
  "Graphic Designer",
  "Brand Designer",
  "Interaction Designer",
  "Motion Designer",
  "Design Systems Engineer",
  "Creative Technologist",
  // Product & Management
  "Product Manager",
  "Associate Product Manager",
  "Technical Product Manager",
  "Product Owner",
  "Program Manager",
  "Project Manager",
  "Scrum Master",
  // DevOps, Cloud, QA & Security
  "DevOps Engineer",
  "Site Reliability Engineer (SRE)",
  "Cloud Engineer",
  "QA Engineer",
  "SDET",
  "Automation Test Engineer",
  "Cybersecurity Analyst",
  "Security Engineer",
  "Network Engineer",
  "Database Administrator",
  // Marketing, Content & Growth
  "Growth Marketer",
  "Digital Marketing Specialist",
  "Performance Marketing Manager",
  "SEO Specialist",
  "Content Writer",
  "Technical Writer",
  "Copywriter",
  "Social Media Manager",
  "Brand Manager",
  // Business, Sales, Finance & Operations
  "Business Analyst",
  "Operations Manager",
  "Strategy Analyst",
  "Management Consultant",
  "Financial Analyst",
  "Accountant",
  "Sales Development Representative (SDR)",
  "Account Executive",
  "Customer Success Manager",
  "Business Development Associate",
  "HR Generalist",
  "Talent Acquisition Specialist",
  // VFX, Animation & Post-production (v6.0.1)
  "Paint Artist",
  "Prep Artist",
  "Paint & Prep Artist",
  "Roto Artist",
  "Roto/Paint Artist",
  "Cleanup Artist",
  "Compositor",
  "2D VFX Artist",
  "VFX Artist",
  "Matchmove Artist",
  "FX Artist",
  "Lighting Artist",
  "3D Artist",
  "3D Modeler",
  "Texturing Artist",
  "Rigging Artist",
  "Animator",
  "3D Animator",
  "2D Animator",
  "Storyboard Artist",
  "Concept Artist",
  "Illustrator",
  // Film, Video & Media
  "Video Editor",
  "Colorist",
  "Motion Graphics Designer",
  "Sound Designer",
  "Production Coordinator",
  "Journalist",
  "Content Producer",
  // Games
  "Game Developer",
  "Game Designer",
  "Game Artist",
  "Unity Developer",
  "Unreal Developer",
  // Core Engineering & Manufacturing
  "Mechanical Engineer",
  "Electrical Engineer",
  "Civil Engineer",
  "Electronics Engineer",
  "Embedded Systems Engineer",
  "Production Engineer",
  "Quality Engineer",
  "Site Engineer",
  "CAD Designer",
  "Architect",
  "Interior Designer",
  // Healthcare & Life Sciences
  "Staff Nurse",
  "Pharmacist",
  "Medical Coder",
  "Clinical Research Associate",
  "Lab Technician",
  "Physiotherapist",
  // Education
  "Teacher",
  "Lecturer",
  "Instructional Designer",
  "Academic Counsellor",
  // Banking, Legal & Customer-facing
  "Relationship Manager",
  "Credit Analyst",
  "Chartered Accountant",
  "Legal Associate",
  "Company Secretary",
  "Customer Support Executive",
  // Fresher / Internship
  "Software Engineering Intern",
  "Product Design Intern",
  "Data Science Intern",
  "Graduate Trainee Engineer",
];

export const ROLE_QUICK_PICKS: string[] = [
  "Software Engineer",
  "Full Stack Engineer",
  "Frontend Engineer",
  "Backend Engineer",
  "Product Designer",
  "UI/UX Designer",
  "Data Analyst",
  "AI/ML Engineer",
  "Product Manager",
  "DevOps Engineer",
];

/** v6.0.1 (GitHub #5): the field / industry the user works in. Free text is fine too. */
export const INDUSTRY_SUGGESTIONS: string[] = [
  "Software & IT",
  "Data & AI",
  "Product & Design",
  "VFX & Animation",
  "Film, TV & Media",
  "Games",
  "Marketing & Advertising",
  "Banking & Finance",
  "Healthcare & Pharma",
  "Education",
  "Core Engineering & Manufacturing",
  "Construction & Architecture",
  "Sales & Business",
  "Legal",
  "Government & Public Sector",
];

/** Role quick picks per industry; an empty or unknown industry gets the general list. */
const ROLE_QUICK_PICKS_BY_INDUSTRY: Array<[RegExp, string[]]> = [
  [/vfx|visual effects|post[\s-]?production/i, ["Paint Artist", "Prep Artist", "Roto/Paint Artist", "Compositor", "2D VFX Artist", "Matchmove Artist", "FX Artist", "Lighting Artist"]],
  [/animation/i, ["Animator", "3D Animator", "2D Animator", "3D Modeler", "Rigging Artist", "Storyboard Artist", "Texturing Artist", "Lighting Artist"]],
  [/film|\btv\b|media|broadcast|journalis/i, ["Video Editor", "Colorist", "Motion Graphics Designer", "Content Producer", "Journalist", "Production Coordinator", "Sound Designer"]],
  [/game/i, ["Game Developer", "Game Designer", "Game Artist", "Unity Developer", "Unreal Developer", "3D Artist", "Concept Artist"]],
  [/health|pharma|medical|hospital/i, ["Staff Nurse", "Pharmacist", "Medical Coder", "Clinical Research Associate", "Lab Technician", "Physiotherapist"]],
  [/educat|teach|school|college/i, ["Teacher", "Lecturer", "Instructional Designer", "Academic Counsellor"]],
  [/manufactur|core engineering|mechanical|electrical|automobile/i, ["Mechanical Engineer", "Electrical Engineer", "Production Engineer", "Quality Engineer", "Electronics Engineer", "Embedded Systems Engineer", "CAD Designer"]],
  [/construct|architect|civil|real estate/i, ["Civil Engineer", "Site Engineer", "Architect", "Interior Designer", "CAD Designer"]],
  [/bank|financ|insurance/i, ["Financial Analyst", "Relationship Manager", "Credit Analyst", "Chartered Accountant", "Accountant", "Business Analyst"]],
  [/market|advertis/i, ["Digital Marketing Specialist", "SEO Specialist", "Content Writer", "Social Media Manager", "Performance Marketing Manager", "Graphic Designer"]],
  [/legal|\blaw\b/i, ["Legal Associate", "Company Secretary"]],
  [/sales|business/i, ["Business Development Associate", "Sales Development Representative (SDR)", "Account Executive", "Customer Success Manager", "Relationship Manager"]],
  [/data|\bai\b|machine learning/i, ["Data Analyst", "Data Scientist", "Data Engineer", "AI/ML Engineer", "Machine Learning Engineer", "Business Intelligence Analyst"]],
  [/product|design|\bux\b/i, ["Product Designer", "UI/UX Designer", "Product Manager", "Graphic Designer", "UX Researcher", "Visual Designer"]],
];

export function roleQuickPicksFor(industry: string | undefined | null): string[] {
  const ind = (industry || "").trim();
  if (ind) {
    for (const [rx, picks] of ROLE_QUICK_PICKS_BY_INDUSTRY) {
      if (rx.test(ind)) return picks;
    }
  }
  return ROLE_QUICK_PICKS;
}

export const SKILL_SUGGESTIONS: string[] = [
  // Programming Languages
  "Python",
  "TypeScript",
  "JavaScript",
  "Java",
  "Go",
  "C++",
  "C#",
  "Rust",
  "SQL",
  "Kotlin",
  "Swift",
  "PHP",
  "Ruby",
  // Frontend & Design
  "React",
  "Next.js",
  "Vue.js",
  "Angular",
  "Tailwind CSS",
  "HTML5",
  "CSS3",
  "Figma",
  "Adobe XD",
  "Illustrator",
  "Photoshop",
  "Prototyping",
  "Wireframing",
  "Design Systems",
  "User Research",
  "Usability Testing",
  "Framer",
  "Webflow",
  // Backend & Databases
  "FastAPI",
  "Django",
  "Flask",
  "Node.js",
  "Express.js",
  "Spring Boot",
  "PostgreSQL",
  "MySQL",
  "MongoDB",
  "Redis",
  "SQLite",
  "GraphQL",
  "REST APIs",
  "Microservices",
  // Cloud & DevOps
  "AWS",
  "Google Cloud (GCP)",
  "Microsoft Azure",
  "Docker",
  "Kubernetes",
  "Terraform",
  "CI/CD",
  "Git",
  "GitHub Actions",
  "Linux",
  "Nginx",
  // AI, ML & Data
  "PyTorch",
  "TensorFlow",
  "Scikit-learn",
  "Pandas",
  "NumPy",
  "LangChain",
  "RAG",
  "LLMs",
  "OpenAI API",
  "Power BI",
  "Tableau",
  "Excel",
  "Apache Spark",
  "Airflow",
  "Snowflake",
  "dbt",
  // Testing & Mobile
  "Playwright",
  "Cypress",
  "Selenium",
  "Pytest",
  "Jest",
  "React Native",
  "Flutter",
  // Product, Marketing & Business
  "Product Strategy",
  "A/B Testing",
  "SEO",
  "Google Analytics",
  "HubSpot",
  "CRM",
  "Notion",
  "Jira",
  "Agile / Scrum",
  "Technical Writing",
  "Stakeholder Management",
  "Financial Modeling",
  // VFX, Animation, Film & Games (v6.0.1)
  "Nuke",
  "Silhouette",
  "Mocha Pro",
  "After Effects",
  "Houdini",
  "Maya",
  "Blender",
  "3ds Max",
  "ZBrush",
  "Substance Painter",
  "Mari",
  "PFTrack",
  "3DEqualizer",
  "Premiere Pro",
  "DaVinci Resolve",
  "Final Cut Pro",
  "Unity",
  "Unreal Engine",
  // Core Engineering & Other fields
  "AutoCAD",
  "SolidWorks",
  "CATIA",
  "Revit",
  "MATLAB",
  "PLC Programming",
  "Tally",
  "GST",
];

export const SKILL_QUICK_PICKS: string[] = [
  "Python",
  "TypeScript",
  "React",
  "Node.js",
  "SQL",
  "Figma",
  "Design Systems",
  "AWS",
  "Docker",
  "Next.js",
];

export const LOCATION_SUGGESTIONS: string[] = [
  "Remote",
  "Remote (India)",
  "Remote (Global)",
  "India",
  // Major & Emerging Indian Tech / Campus Cities
  "Bengaluru",
  "Hyderabad",
  "Pune",
  "Mumbai",
  "Navi Mumbai",
  "Thane",
  "Delhi NCR",
  "New Delhi",
  "Gurugram",
  "Noida",
  "Greater Noida",
  "Faridabad",
  "Ghaziabad",
  "Chennai",
  "Bhubaneswar",
  "Cuttack",
  "Rourkela",
  "Odisha",
  // v6 India: more Odisha towns
  "Berhampur",
  "Sambalpur",
  "Balasore",
  "Puri",
  "Baripada",
  "Jharsuguda",
  "Angul",
  "Bhadrak",
  "Jajpur",
  "Kendrapara",
  "Paradip",
  "Koraput",
  "Jeypore",
  "Bargarh",
  "Bolangir",
  "Dhenkanal",
  "Keonjhar",
  "Rayagada",
  "Sundargarh",
  "Talcher",
  "Kolkata",
  "Howrah",
  "Durgapur",
  "Siliguri",
  "Ahmedabad",
  "Gandhinagar",
  "Surat",
  "Vadodara",
  "Rajkot",
  "Jaipur",
  "Jodhpur",
  "Udaipur",
  "Kota",
  "Chandigarh",
  "Mohali",
  "Panchkula",
  "Kochi",
  "Thiruvananthapuram",
  "Kozhikode",
  "Indore",
  "Bhopal",
  "Coimbatore",
  "Madurai",
  "Tiruchirappalli",
  "Visakhapatnam",
  "Vijayawada",
  "Tirupati",
  "Warangal",
  "Mysuru",
  "Mangaluru",
  "Hubballi",
  "Nagpur",
  "Nashik",
  "Aurangabad",
  "Lucknow",
  "Kanpur",
  "Varanasi",
  "Prayagraj",
  "Patna",
  "Ranchi",
  "Jamshedpur",
  "Dhanbad",
  "Raipur",
  "Bhilai",
  "Guwahati",
  "Dehradun",
  "Haridwar",
  "Shimla",
  "Goa",
  "Puducherry",
  "Jammu",
  "Srinagar",
  // Global Hubs
  "United States (Remote)",
  "San Francisco",
  "New York",
  "Seattle",
  "Austin",
  "Boston",
  "Chicago",
  "Los Angeles",
  "London",
  "Manchester",
  "Berlin",
  "Munich",
  "Amsterdam",
  "Dublin",
  "Paris",
  "Zurich",
  "Singapore",
  "Dubai",
  "Abu Dhabi",
  "Toronto",
  "Vancouver",
  "Sydney",
  "Melbourne",
  "Tokyo",
];

export const LOCATION_ALIASES: Record<string, string[]> = {
  Bhubaneswar: ["bbsr", "bhubaneshwar", "bhubneswar"],
  Cuttack: ["ctc"],
  Rourkela: ["rkl"],
  Odisha: ["orissa"],
  Berhampur: ["brahmapur", "behrampur"], // v6 India
  Balasore: ["baleswar"],
  Bolangir: ["balangir"],
  Keonjhar: ["kendujhar"],
  Paradip: ["paradeep"],
  Bengaluru: ["blr", "bangalore", "banglore"],
  Hyderabad: ["hyd", "cyberabad"],
  Pune: ["pnq", "poona"],
  Mumbai: ["bom", "bombay"],
  "Delhi NCR": ["ncr", "del", "delhi"],
  Gurugram: ["gurgaon", "ggn"],
  Chennai: ["maa", "madras"],
  Kolkata: ["ccu", "calcutta"],
  Visakhapatnam: ["vizag", "vtz", "waltair"],
  Thiruvananthapuram: ["trivandrum", "tvm"],
  Kochi: ["cochin", "ernakulam", "cok"],
  Mysuru: ["mysore", "myq"],
  Mangaluru: ["mangalore", "ixe"],
  Tiruchirappalli: ["trichy", "trz"],
  Ahmedabad: ["amd"],
  Vadodara: ["baroda", "bdq"],
  Chandigarh: ["ixc", "tricity"],
  Jaipur: ["jai"],
  Indore: ["idr"],
  Coimbatore: ["cjb", "kovai"],
  Vijayawada: ["vga", "bza"],
  Nagpur: ["nag"],
  Lucknow: ["lko"],
  Patna: ["pat"],
  Ranchi: ["ixr"],
  Raipur: ["rpr"],
  Guwahati: ["gau"],
  Dehradun: ["ded"],
  Prayagraj: ["allahabad"],
  Varanasi: ["banaras", "kashi", "vns"],
  "Remote (India)": ["wfh india", "work from home india", "india remote"],
  "Remote (Global)": ["anywhere", "worldwide"],
  "San Francisco": ["sf", "bay area", "silicon valley"],
  "New York": ["ny", "nyc"],
  London: ["ldn"],
  Singapore: ["sg", "sgp"],
  Dubai: ["dxb"],
};

// v6 India: one-click location presets (each adds several locations)
export interface LocationPreset {
  id: string;
  label: string;
  values: string[];
}

export const LOCATION_PRESETS: LocationPreset[] = [
  { id: "bhubaneswar", label: "Bhubaneswar", values: ["Bhubaneswar"] },
  {
    id: "all_odisha",
    label: "All Odisha",
    values: ["Odisha", "Bhubaneswar", "Cuttack", "Rourkela", "Berhampur", "Sambalpur", "Balasore"],
  },
  { id: "remote_india", label: "Remote (India)", values: ["Remote (India)"] },
  {
    id: "tech_hubs",
    label: "Bengaluru + Hyderabad + Pune (tech hubs)",
    values: ["Bengaluru", "Hyderabad", "Pune"],
  },
];

export const LOCATION_QUICK_PICKS: string[] = [
  "Remote",
  "Bengaluru",
  "Hyderabad",
  "Pune",
  "Mumbai",
  "Delhi NCR",
  "Chennai",
  "Bhubaneswar",
  "India",
];

export const EXCLUDED_KEYWORD_SUGGESTIONS: string[] = [
  "unpaid",
  "commission only",
  "cold calling",
  "night shift",
  "unpaid internship",
  "BPO",
  "door to door",
  "crypto",
  "gambling",
  "senior staff only",
  "security clearance",
];

export const EXCLUDED_KEYWORD_QUICK_PICKS: string[] = [
  "unpaid",
  "commission only",
  "cold calling",
  "night shift",
  "BPO",
];

const ROLE_ALIASES: Array<[RegExp, string]> = [
  [/\b(?:ui\/ux|ux\/ui|ux design|ui design)\b/i, "UI/UX Designer"],
  [/\bproduct design(?:er)?\b/i, "Product Designer"],
  [/\bgraphic design(?:er)?\b/i, "Graphic Designer"],
  [/\bfrontend|front-end\b/i, "Frontend Engineer"],
  [/\bbackend|back-end\b/i, "Backend Engineer"],
  [/\bfull[\s-]?stack\b/i, "Full Stack Engineer"],
  [/\bsoftware engineer(?:ing)?|software developer|\bsde\b/i, "Software Engineer"],
  [/\b(?:ai\/ml|machine learning|deep learning)\b/i, "AI/ML Engineer"],
  [/\bdata analyst\b/i, "Data Analyst"],
  [/\bdata scientist\b/i, "Data Scientist"],
  [/\bdata engineer\b/i, "Data Engineer"],
  [/\bproduct manager\b/i, "Product Manager"],
  [/\bdevops\b/i, "DevOps Engineer"],
  [/\bqa engineer|quality assurance|\bsdet\b/i, "QA Engineer"],
  [/\bandroid\b/i, "Android Developer"],
  [/\bios developer\b/i, "iOS Developer"],
  [/\bbusiness analyst\b/i, "Business Analyst"],
  [/\btechnical writer\b/i, "Technical Writer"],
  [/\broto\s*\/\s*paint\b|\bpaint\s*(?:&|and)\s*prep\b/i, "Roto/Paint Artist"],
  [/\bcompositor\b|\bcompositing artist\b/i, "Compositor"],
  [/\bmatch\s*-?move\b/i, "Matchmove Artist"],
  [/\bvideo editor\b/i, "Video Editor"],
];

const SKILL_ALIASES: Array<[RegExp, string]> = [
  [/\bnext\.?js\b/i, "Next.js"],
  [/\breact\.?js\b|\breact\b/i, "React"],
  [/\bnode\.?js\b/i, "Node.js"],
  [/\bvue\.?js\b/i, "Vue.js"],
  [/\btailwind\b/i, "Tailwind CSS"],
  [/\btype\s?script\b/i, "TypeScript"],
  [/\bjava\s?script\b/i, "JavaScript"],
  [/\bpostgres(?:ql)?\b/i, "PostgreSQL"],
  [/\bgcp|google cloud\b/i, "Google Cloud (GCP)"],
  [/\bazure\b/i, "Microsoft Azure"],
  [/\baws|amazon web services\b/i, "AWS"],
  [/\brest\s?apis?\b/i, "REST APIs"],
  [/\bdesign systems?\b/i, "Design Systems"],
  [/\buser research\b/i, "User Research"],
  [/\bprototyping\b/i, "Prototyping"],
  [/\bwireframing\b/i, "Wireframing"],
  [/\bfigma\b/i, "Figma"],
];

function escapeRegex(literal: string): string {
  return literal.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function matchesWholeTerm(text: string, term: string): boolean {
  const escaped = escapeRegex(term);
  const pattern = new RegExp(`(?:^|[^a-z0-9])${escaped}(?=$|[^a-z0-9])`, "i");
  return pattern.test(text);
}

/** Scan parsed resume text locally (zero AI tokens) and suggest matching roles & skills. */
export function extractResumeSuggestions(resumeText: string): {
  roles: string[];
  skills: string[];
} {
  const clean = (resumeText || "").trim();
  if (!clean) return { roles: [], skills: [] };

  const roles: string[] = [];
  const addRole = (r: string) => {
    if (!roles.some((x) => x.toLowerCase() === r.toLowerCase())) {
      roles.push(r);
    }
  };

  for (const [rx, canonical] of ROLE_ALIASES) {
    if (rx.test(clean)) addRole(canonical);
  }
  for (const role of ROLE_SUGGESTIONS) {
    if (roles.length >= 8) break;
    if (matchesWholeTerm(clean, role)) addRole(role);
  }

  const skills: string[] = [];
  const addSkill = (s: string) => {
    if (!skills.some((x) => x.toLowerCase() === s.toLowerCase())) {
      skills.push(s);
    }
  };

  for (const [rx, canonical] of SKILL_ALIASES) {
    if (rx.test(clean)) addSkill(canonical);
  }
  for (const skill of SKILL_SUGGESTIONS) {
    if (skills.length >= 12) break;
    if (skill.length <= 2 && skill !== "Go" && skill !== "C#") continue;
    if (matchesWholeTerm(clean, skill)) addSkill(skill);
  }

  return {
    roles: roles.slice(0, 8),
    skills: skills.slice(0, 12),
  };
}

const STEP_TYPE_LABELS: Record<string, string> = {
  FETCH_COURSE_LINKS: "Fetch course links",
  FETCH_COURSE_DETAILS: "Fetch course details",
  FETCH_COURSE_CATEGORY_LINKS: "Fetch category links",
  FETCH_PAGINATED_URLS: "Fetch multiple pages",
  FETCH_SINGLE_URL: "Fetch single page",
};

export function displayStepType(stepType: string) {
  if (stepType in STEP_TYPE_LABELS) {
    return STEP_TYPE_LABELS[stepType];
  }
  return stepType;
}

const CALL_SITE_LABELS: Record<string, string> = {
  agentic_crawl: "Agentic crawl",
  detectCatalogueType: "Catalogue type detection",
  detectPageCount: "Page count detection",
  detectPageType: "Page type detection",
  detectPagination: "Pagination detection",
  detectUrlRegexp: "URL pattern detection",
  determinePresenceOfEntity: "Entity presence check",
  exploreAdditionalPages: "Additional page exploration",
  extractCourseDataItem: "Course data extraction",
  extractEntityData: "Entity data extraction",
};

export function displayCallSite(callSite: string) {
  if (callSite in CALL_SITE_LABELS) {
    return CALL_SITE_LABELS[callSite];
  }
  return callSite;
}

export function base64Img(base64Image: string) {
  const url = `data:image/webp;base64,${base64Image}`;
  return <img src={url} />;
}

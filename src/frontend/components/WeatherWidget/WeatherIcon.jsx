const CLOUD = "M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9Z";
const CLOUD_TOP = "M4 14.899A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242";

const ICONS = {
 clear: (
  <>
   <circle cx="12" cy="12" r="4" />
   <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" />
  </>
 ),
 partly_cloudy: (
  <>
   <path d="M12 2v2M4.93 4.93l1.41 1.41M20 12h2M19.07 4.93l-1.41 1.41" />
   <path d="M15.947 12.65a4 4 0 0 0-5.925-4.128" />
   <path d="M13 22H7a5 5 0 1 1 4.9-6H13a3 3 0 0 1 0 6Z" />
  </>
 ),
 cloudy: <path d={CLOUD} />,
 fog: (
  <>
   <path d={CLOUD_TOP} />
   <path d="M16 17H7M17 21H9" />
  </>
 ),
 drizzle: (
  <>
   <path d={CLOUD_TOP} />
   <path d="M8 19v1M8 14v1M16 19v1M16 14v1M12 21v1M12 16v1" />
  </>
 ),
 rain: (
  <>
   <path d={CLOUD_TOP} />
   <path d="M16 14v6M8 14v6M12 16v6" />
  </>
 ),
 snow: (
  <>
   <path d={CLOUD_TOP} />
   <path d="M8 15h.01M8 19h.01M12 17h.01M12 21h.01M16 15h.01M16 19h.01" />
  </>
 ),
 thunderstorm: (
  <>
   <path d="M6 16.326A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 .5 8.973" />
   <path d="m13 12-3 5h4l-3 5" />
  </>
 ),
 unknown: (
  <>
   <circle cx="12" cy="12" r="10" />
   <path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3M12 17h.01" />
  </>
 ),
};

export default function WeatherIcon({ condition, size = 24 }) {
 return (
  <svg
   width={size}
   height={size}
   viewBox="0 0 24 24"
   fill="none"
   stroke="currentColor"
   strokeWidth="1.8"
   strokeLinecap="round"
   strokeLinejoin="round"
   aria-hidden="true"
  >
   {ICONS[condition] ?? ICONS.unknown}
  </svg>
 );
}

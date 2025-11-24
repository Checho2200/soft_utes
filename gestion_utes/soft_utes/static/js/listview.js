'use strict';
// Generic helpers for list views could go here if needed in future (debounce, etc.)
function debounce(fn, wait = 300) {
  let t;
  return (...args) => {
    clearTimeout(t);
    t = setTimeout(() => fn.apply(null, args), wait);
  };
}

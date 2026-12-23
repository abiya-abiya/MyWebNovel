/** The secret part of a link from our emails: /uz/verify-email#SECRET */
export function tokenFromAddress() {
  // "-" is never a real token, so an address without one gives "link not valid".
  return window.location.hash.slice(1) || "-";
}

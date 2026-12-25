/* Certificates (owner, 27 November): the address to share and the share links for LinkedIn, X, WhatsApp and
   Facebook. The shared address is /c/<id>: the backend answers it with the card tags those sites read, then sends
   people on to /certificates/<id>. Same file on both designs. */
import type { Certificate } from "./api";

export const ISSUER = "LabBox by Telusko";

export function shareUrl(id: string): string {
  return `${window.location.origin}/c/${id}`;
}

export function imageUrl(id: string): string {
  return `/api/certificates/${encodeURIComponent(id)}/image.jpg`;
}

/** The QR code on a certificate: the address of its /verify page, where the server shows its own record. */
export function qrUrl(id: string): string {
  return `/api/certificates/${encodeURIComponent(id)}/qr.svg`;
}

/** A certificate has one date, the one in India (UTC + 5:30), wherever it is read: on its page, on /verify, in the picture
 * and on LinkedIn (backend: certificates.issued_day). In the reader's own time zone a genuine one could look altered. */
export function issuedDay(iso: string): { day: number; month: number; year: number } {
  const d = new Date(new Date(iso.endsWith("Z") ? iso : `${iso}Z`).getTime() + 5.5 * 3_600_000);
  return { day: d.getUTCDate(), month: d.getUTCMonth() + 1, year: d.getUTCFullYear() };
}

export function issuedOn(iso: string): string {
  const { day, month, year } = issuedDay(iso);
  return new Date(Date.UTC(year, month - 1, day)).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
}

function shareText(c: Certificate): string {
  return `I completed ${c.lab_title} on ${ISSUER}: ${c.tasks_passed} hands-on tasks passed on a real machine.`;
}

export interface ShareLink { key: string; label: string; href: string }

export function shareLinks(c: Certificate): ShareLink[] {
  const url = shareUrl(c.id);
  const issued = issuedDay(c.issued_at);
  const enc = encodeURIComponent;
  // LinkedIn's "Add to profile" form for Licenses and certifications, filled in.
  const addToProfile =
    "https://www.linkedin.com/profile/add?startTask=CERTIFICATION_NAME" +
    `&name=${enc(c.lab_title)}&organizationName=${enc(ISSUER)}` +
    `&issueYear=${issued.year}&issueMonth=${issued.month}` +
    `&certUrl=${enc(url)}&certId=${enc(c.id)}`;
  return [
    { key: "linkedin-profile", label: "Add to LinkedIn profile", href: addToProfile },
    { key: "linkedin", label: "Post on LinkedIn", href: `https://www.linkedin.com/sharing/share-offsite/?url=${enc(url)}` },
    { key: "x", label: "Post on X", href: `https://x.com/intent/post?text=${enc(shareText(c))}&url=${enc(url)}` },
    { key: "whatsapp", label: "WhatsApp", href: `https://wa.me/?text=${enc(`${shareText(c)} ${url}`)}` },
    { key: "facebook", label: "Facebook", href: `https://www.facebook.com/sharer/sharer.php?u=${enc(url)}` },
  ];
}

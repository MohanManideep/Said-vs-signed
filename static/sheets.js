// The pages of the policy before they are sent: preview, order, remove, and black out details. All of it happens on the visitor's device.
import { fit, LARGEST, openPdf } from "./page.js";

const canvasOf = (image, longest) => { const canvas = document.createElement("canvas"); fit(canvas, image, longest); return canvas; };

/** One sheet for each photo and for each page of a PDF. draw(longest) gives a fresh canvas. covers are boxes, as parts of the width and height. */
export async function sheetsFrom(file) {
  if (file.type.startsWith("image/")) {
    const draw = async longest => {
      const image = await createImageBitmap(file, { imageOrientation: "from-image" });
      const canvas = canvasOf(image, longest);
      image.close();
      return canvas;
    };
    await draw(50); // fails here if this is not a photo we can open
    return [{ file, number: 1, of: 1, draw, covers: [] }];
  }
  const pdf = await openPdf(file);
  return Array.from({ length: pdf.numPages }, (_, i) => ({
    file, number: i + 1, of: pdf.numPages, covers: [],
    async draw(longest) {
      const page = await pdf.getPage(i + 1), size = page.getViewport({ scale: 1 });
      const viewport = page.getViewport({ scale: longest / Math.max(size.width, size.height) });
      const canvas = document.createElement("canvas");
      canvas.width = viewport.width; canvas.height = viewport.height;
      await page.render({ canvas, viewport }).promise;
      return canvas;
    },
  }));
}
/** The sheet as it will be sent, with the black boxes painted into the picture. */
export async function paint(sheet, longest) {
  const canvas = await sheet.draw(longest), pen = canvas.getContext("2d");
  pen.fillStyle = "#000";
  for (const [x, y, w, h] of sheet.covers) pen.fillRect(x * canvas.width, y * canvas.height, w * canvas.width, h * canvas.height);
  return canvas;
}
const blobOf = (canvas, quality) => new Promise(done => canvas.toBlob(done, "image/jpeg", quality));
export async function thumb(sheet) {
  if (sheet.url) URL.revokeObjectURL(sheet.url);
  sheet.url = URL.createObjectURL(await blobOf(await paint(sheet, 420), 0.8));
  return sheet.url;
}
/** A PDF that nobody changed goes as it is. Otherwise every sheet goes as a picture, so nothing under a black box leaves the device. */
export async function filesToSend(sheets) {
  const [first] = sheets;
  if (first.file.type === "application/pdf" && sheets.length === first.of && sheets.every((s, i) => s.file === first.file && s.number === i + 1 && !s.covers.length)) return [first.file];
  const files = [];
  for (const sheet of sheets) { // one at a time, to spare the phone's memory
    files.push(new File([await blobOf(await paint(sheet, LARGEST), 0.88)], `page-${files.length + 1}.jpg`, { type: "image/jpeg" }));
  }
  return files;
}
/** Lets the visitor drag black boxes over a sheet. Gives a function that takes the last box away. */
export async function coverTool(canvas, sheet, changed) {
  const clean = await sheet.draw(1400);
  canvas.width = clean.width; canvas.height = clean.height;
  const pen = canvas.getContext("2d");
  let from = null, now = null;
  const redraw = () => {
    pen.drawImage(clean, 0, 0); pen.fillStyle = "#000";
    for (const [x, y, w, h] of now ? [...sheet.covers, now] : sheet.covers) pen.fillRect(x * canvas.width, y * canvas.height, w * canvas.width, h * canvas.height);
  };
  const spot = e => { const r = canvas.getBoundingClientRect(); return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height].map(n => Math.min(1, Math.max(0, n))); };
  canvas.onpointerdown = e => { from = spot(e); canvas.setPointerCapture(e.pointerId); };
  canvas.onpointermove = e => {
    if (!from) return;
    const [x, y] = spot(e);
    now = [Math.min(x, from[0]), Math.min(y, from[1]), Math.abs(x - from[0]), Math.abs(y - from[1])];
    redraw();
  };
  canvas.onpointerup = canvas.onpointercancel = () => {
    if (now && now[2] > 0.01 && now[3] > 0.004) { sheet.covers.push(now); changed(); }
    from = now = null; redraw();
  };
  redraw();
  return () => { sheet.covers.pop(); redraw(); changed(); };
}

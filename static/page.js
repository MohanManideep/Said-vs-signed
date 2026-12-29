export const LARGEST = 2200;
export function fit(canvas, image, longest) {
  const scale = Math.min(1, longest / Math.max(image.width, image.height));
  canvas.width = Math.round(image.width * scale);
  canvas.height = Math.round(image.height * scale);
  canvas.getContext("2d").drawImage(image, 0, 0, canvas.width, canvas.height);
}
/** Loads the PDF reader in advance. */
export const getReady = () => import("./pdfjs/pdf.min.mjs").catch(() => {});
export async function openPdf(file) {
  const pdfjs = await import("./pdfjs/pdf.min.mjs");
  const at = path => new URL(path, document.baseURI).href;
  pdfjs.GlobalWorkerOptions.workerSrc = at("pdfjs/pdf.worker.min.mjs");
  return pdfjs.getDocument({ data: await file.arrayBuffer(), wasmUrl: at("pdfjs/wasm/"), isEvalSupported: false }).promise;
}
// Draws one page of the policy from the files that were sent: one PDF, or one picture for each page.
export async function drawPage(canvas, number, width, files) {
  if (files?.[0].type.startsWith("image/")) return fit(canvas, await createImageBitmap(files[number - 1]), LARGEST);
  const pdf = await openPdf(files?.[0] ?? await fetch("api/sample/policy.pdf"));
  try {
    const page = await pdf.getPage(number);
    const pixels = width * Math.min(devicePixelRatio || 1, 2);
    const viewport = page.getViewport({ scale: pixels / page.getViewport({ scale: 1 }).width });
    canvas.width = viewport.width;
    canvas.height = viewport.height;
    await page.render({ canvas, viewport }).promise;
  } finally { pdf.loadingTask.destroy(); }
}

const LARGEST = 2200;
function fit(canvas, image, longest) {
  const scale = Math.min(1, longest / Math.max(image.width, image.height));
  canvas.width = Math.round(image.width * scale);
  canvas.height = Math.round(image.height * scale);
  canvas.getContext("2d").drawImage(image, 0, 0, canvas.width, canvas.height);
}
// Phone photos are large and may be stored sideways. Upload a smaller, upright copy. Other files stay as they are.
export async function shrinkPhoto(file) {
  if (!file.type.startsWith("image/")) return file;
  const image = await createImageBitmap(file, { imageOrientation: "from-image" });
  const canvas = document.createElement("canvas");
  fit(canvas, image, LARGEST);
  image.close();
  const small = await new Promise(done => canvas.toBlob(done, "image/jpeg", 0.88));
  return new File([small], file.name.replace(/\.\w+$/, "") + ".jpg", { type: "image/jpeg" });
}
/** Loads the PDF reader in advance. */
export const getReady = () => import("./pdfjs/pdf.min.mjs").catch(() => {});
// Draws one page of the policy from the files the visitor chose: one PDF, or one photo for each page.
export async function drawPage(canvas, number, width, files) {
  if (files?.[0].type.startsWith("image/")) return fit(canvas, await createImageBitmap(files[number - 1]), LARGEST);
  const file = files?.[0];
  const pdfjs = await import("./pdfjs/pdf.min.mjs");
  const at = path => new URL(path, document.baseURI).href;
  pdfjs.GlobalWorkerOptions.workerSrc = at("pdfjs/pdf.worker.min.mjs");
  const data = await (file ?? await fetch("api/sample/policy.pdf")).arrayBuffer();
  const loading = pdfjs.getDocument({ data, wasmUrl: at("pdfjs/wasm/"), isEvalSupported: false });
  try {
    const page = await (await loading.promise).getPage(number);
    const pixels = width * Math.min(devicePixelRatio || 1, 2);
    const viewport = page.getViewport({ scale: pixels / page.getViewport({ scale: 1 }).width });
    canvas.width = viewport.width;
    canvas.height = viewport.height;
    await page.render({ canvas, viewport }).promise;
  } finally { loading.destroy(); }
}

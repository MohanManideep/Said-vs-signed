// Draws one page of the policy. The PDF stays in the browser.
export async function drawPage(canvas, number, width, file) {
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

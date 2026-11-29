const downloadLink = document.getElementById("download");
let downloading = false;
downloadLink.onclick = async event => {
  event.preventDefault();
  if (downloading) return;
  downloading = true;
  const decode = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
  try {
    const response = await fetch("zip-layout.json");
    if (!response.ok) throw Error(response.status);
    const layout = await response.json();
    const pieces = [];
    for (let start = 0; start < layout.entries.length; start += 6) {
      const batch = layout.entries.slice(start, start + 6);
      const files = await Promise.all(batch.map(async ([header, url, size]) => {
        const result = await fetch(url);
        if (!result.ok) throw Error(result.status);
        const data = await result.blob();
        if (data.size !== size) throw Error(url);
        return [decode(header), data];
      }));
      pieces.push(...files.flat());
      downloadLink.textContent = L("打包离线回放","Preparing offline replay")+" "+pieces.length/2+" / "+layout.entries.length;
    }
    const address = URL.createObjectURL(new Blob([...pieces,decode(layout.end)], {type:"application/zip"}));
    const save = document.createElement("a");
    save.href = address;
    save.download = layout.filename;
    save.click();
    setTimeout(()=>URL.revokeObjectURL(address),60000);
    downloadLink.textContent = L(downloadLink.dataset.zh,downloadLink.dataset.en);
  } catch {
    downloadLink.textContent = L("下载中断，点击重试","Download interrupted. Click to retry.");
  } finally {
    downloading = false;
  }
};

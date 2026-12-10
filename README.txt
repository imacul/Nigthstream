NIGHTSTREAM — Personal streaming library

Run locally: open index.html in a modern browser, or preferably run a local HTTP server from this folder:
  python -m http.server 8000
Then visit http://localhost:8000 . Use the same browser and URL each time.

Upload a title, season number, multiple episodes and an optional cover. Videos are copied to IndexedDB on your device. The browser controls available storage and may evict it; retain original files. MP4 H.264/AAC and WebM are recommended. MKV/AVI and some other codecs may not play natively. Autoplay next episode starts five seconds after the previous one ends. Browser autoplay policies can require pressing play. The library is local only, with no account, cloud sync, or transcoding. Use videos you have permission to store and play.

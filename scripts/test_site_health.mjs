import http from 'http';

async function test() {
  const pageRes = await fetch('http://localhost:3000');
  console.log('GET / -> Status:', pageRes.status);
  const text = await pageRes.text();
  console.log('HTML size:', text.length, 'chars');

  const chunkRegex = /src="(\/_next\/static\/[^"]+)"/g;
  const cssRegex = /href="(\/_next\/static\/[^"]+\.css)"/g;
  
  const chunkMatches = [];
  let m;
  while ((m = chunkRegex.exec(text)) !== null) chunkMatches.push(m[1]);
  
  const cssMatches = [];
  while ((m = cssRegex.exec(text)) !== null) cssMatches.push(m[1]);

  console.log(`Discovered ${chunkMatches.length} JS chunk(s) and ${cssMatches.length} CSS file(s).`);

  let failed = 0;
  for (const url of [...chunkMatches.slice(0, 10), ...cssMatches]) {
    const res = await fetch('http://localhost:3000' + url);
    if (res.status !== 200) {
      console.error('FAILED asset:', url, '-> Status:', res.status);
      failed++;
    }
  }

  if (failed === 0) {
    console.log('SUCCESS: All sampled JavaScript chunks and CSS files loaded with HTTP 200 OK!');
  } else {
    console.error(`FAILURE: ${failed} assets failed to load.`);
  }

  const apiRes = await fetch('http://127.0.0.1:8001/health');
  const apiData = await apiRes.json();
  console.log('FastAPI Backend:', apiData.status, '| Uptime:', apiData.uptime_seconds);
}

test().catch(e => {
  console.error('Test error:', e);
  process.exit(1);
});

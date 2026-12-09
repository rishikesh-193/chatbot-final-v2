/**
 * URL Security & Markdown Link Safety Test
 * Tests the strengthened isSafeUrl logic against malicious, protocol-relative,
 * pseudo-protocol, and malformed URLs.
 */

// Implementation mirroring components/Chatbot.tsx isSafeUrl
function isSafeUrl(href) {
  if (!href || typeof href !== 'string') return false;
  const trimmed = href.trim();
  if (!trimmed) return false;

  // 1. Explicitly reject control characters and dangerous pseudo-protocols
  if (/[\x00-\x1f\x7f]/.test(trimmed)) return false;
  if (/^(javascript|data|vbscript|file|blob|about|chrome|intent):/i.test(trimmed)) {
    return false;
  }

  // 2. Reject protocol-relative external URLs (e.g. "//evil.com")
  if (trimmed.startsWith('//')) {
    return false;
  }

  // 3. Approved relative internal routes: must start with '/' followed by path, or '#' or '?'
  if (trimmed.startsWith('/') && !trimmed.startsWith('//')) {
    if (/[\s\\]/.test(trimmed)) return false;
    return true;
  }
  if (trimmed.startsWith('#') || trimmed.startsWith('?')) {
    return !/[\s]/.test(trimmed);
  }

  // 4. Absolute URLs: Allow strictly http: and https: protocols with valid hostname
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol === 'http:' || parsed.protocol === 'https:') {
      return Boolean(parsed.hostname && parsed.hostname.length > 0);
    }
    return false;
  } catch {
    // Malformed URL or unparseable scheme
    return false;
  }
}

const testCases = [
  // Legitimate Safe URLs
  { url: 'https://mlrit.ac.in', expected: true, reason: 'Official HTTPS portal' },
  { url: 'https://mlrit.ac.in/placements/placement-statistics-2026/', expected: true, reason: 'Deep HTTPS placement page' },
  { url: 'http://mlrit.ac.in/admissions', expected: true, reason: 'HTTP legitimate route' },
  { url: '/placements', expected: true, reason: 'Approved relative route' },
  { url: '/departments/cse', expected: true, reason: 'Approved relative nested route' },
  { url: '#overview', expected: true, reason: 'Approved anchor hash link' },
  { url: '?query=1', expected: true, reason: 'Approved query param link' },

  // Malicious Pseudo-Protocols
  { url: 'javascript:alert(document.domain)', expected: false, reason: 'Classic JavaScript XSS pseudo-protocol' },
  { url: 'JavaScript:alert(1)', expected: false, reason: 'Mixed-case JavaScript pseudo-protocol' },
  { url: '  javascript:alert(1)  ', expected: false, reason: 'Whitespace-padded javascript:' },
  { url: 'data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==', expected: false, reason: 'Data URI HTML injection' },
  { url: 'vbscript:msgbox(1)', expected: false, reason: 'VBScript pseudo-protocol' },
  { url: 'file:///C:/Windows/System32/cmd.exe', expected: false, reason: 'Local file system URI scheme' },
  { url: 'blob:https://mlrit.ac.in/uuid-1234', expected: false, reason: 'Blob scheme' },
  { url: 'about:blank', expected: false, reason: 'About URI scheme' },
  { url: 'chrome://settings', expected: false, reason: 'Browser internal scheme' },

  // Protocol-Relative External URLs
  { url: '//attacker.com/steal-session', expected: false, reason: 'Protocol-relative external URL' },
  { url: '///evil.com', expected: false, reason: 'Triple-slash protocol-relative URL' },

  // Unexpected Schemes & Malformed URLs
  { url: 'ftp://ftp.example.com/file.zip', expected: false, reason: 'FTP scheme not allowed' },
  { url: 'gopher://gopher.example.com', expected: false, reason: 'Obsolete/unexpected scheme' },
  { url: 'tel:+919652226061', expected: false, reason: 'Tel link (must use designated phone component)' },
  { url: 'mailto:info@mlrinstitutions.ac.in', expected: false, reason: 'Mailto link (must use email component)' },
  { url: 'https://', expected: false, reason: 'Malformed URL missing hostname' },
  { url: 'http://', expected: false, reason: 'Malformed URL missing hostname' },
  { url: 'ht@tp://bad', expected: false, reason: 'Malformed protocol string' },
  { url: '/path with spaces/test', expected: false, reason: 'Malformed relative path with unencoded spaces' },
  { url: '/path\\with\\backslashes', expected: false, reason: 'Malformed path with backslashes' },
  { url: '\x00javascript:alert(1)', expected: false, reason: 'Null-byte prepended pseudo-protocol' },
  { url: '', expected: false, reason: 'Empty string' },
];

console.log('================================================================================');
console.log('RUNNING URL SECURITY VALIDATION TEST SUITE');
console.log('================================================================================');

let passed = 0;
let failed = 0;

for (const tc of testCases) {
  const result = isSafeUrl(tc.url);
  if (result === tc.expected) {
    passed++;
    console.log(`[PASS] ${tc.reason}: '${tc.url}' -> ${result}`);
  } else {
    failed++;
    console.error(`[FAIL] ${tc.reason}: '${tc.url}' -> got ${result}, expected ${tc.expected}`);
  }
}

console.log('================================================================================');
console.log(`RESULTS: ${passed}/${testCases.length} tests passed (${failed} failures).`);
console.log('================================================================================');

if (failed > 0) {
  process.exit(1);
} else {
  process.exit(0);
}


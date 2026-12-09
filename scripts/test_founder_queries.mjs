const queries = [
  'marri laxman reddy',
  'abt marri laxman reddy',
  'about marri laxman reddy',
  'who is marri laxman reddy',
  'who is marri laxman reddy?',
  'tell me about marri laxman reddy',
  'what about marri laxman reddy',
  'laxman reddy',
  'marri lakshman reddy',
  'who is laxman reddy',
  'legacy'
];

async function run() {
  for (const q of queries) {
    try {
      const res = await fetch('http://127.0.0.1:8001/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: q })
      });
      const d = await res.json();
      console.log(`Query: "${q}"`);
      console.log(`  Target: ${d.navigation_target} | URL: ${d.navigation_url}`);
      console.log(`  Ans: ${d.answer ? d.answer.slice(0, 100).replace(/\n/g, ' ') : 'EMPTY'}`);
    } catch (e) {
      console.error(`Query: "${q}" ERROR:`, e.message);
    }
  }
}
run();

const queries = [
  "mari laxman redy",
  "marri lakshman redy",
  "mari laksman reddey",
  "mari lxman redi",
  "abt mari laxmn redy",
  "tell me abt mari lakshman redi",
  "what about laxman redy",
  "who is mari laxman redy",
  "marrilaxmanreddy",
  "lxmn rdy",
  "marri laxmin reddy",
  "who founded mlrit - is it mari laxman redi?"
];

async function run() {
  let passed = 0;
  for (const q of queries) {
    try {
      const res = await fetch('http://127.0.0.1:8001/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: q })
      });
      const d = await res.json();
      const ans = d.answer || '';
      const ok = (d.navigation_target === 'about' || d.navigation_target === 'founder') && 
                 (ans.includes('Marri Laxman Reddy') || ans.includes('Founder'));
      if (ok) passed++;
      console.log(`[${ok ? 'PASS' : 'FAIL'}] "${q}"`);
      console.log(`  -> Nav: ${d.navigation_target} | ${d.navigation_url}`);
      console.log(`  -> Ans: ${ans.slice(0, 90).replace(/\n/g, ' ')}...`);
    } catch (e) {
      console.error(`"${q}" ERROR:`, e.message);
    }
  }
  console.log(`\nResults: ${passed}/${queries.length} passed.`);
}
run();

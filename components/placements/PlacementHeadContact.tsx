// Head of Placements contact card shown in every /placements hero.
// Details are fixed (not read from the CMS contacts list on the support page).

const CONTACT = {
  name: 'Ravi Chandra.P',
  designation: 'Head-Placements & Industry Relations',
  mobile: '98499 91299',
  tel: '+919849991299',
  email: 'ravichandra@mlrinstitutions.ac.in',
};

export default function PlacementHeadContact({ className = '' }: { className?: string }) {
  return (
    <div
      className={`w-full max-w-[360px] rounded-2xl border border-white/20 bg-black/40 backdrop-blur-md p-5 text-white ${className}`}
    >
      <div className="font-sans font-extrabold text-[1.05rem] leading-tight">{CONTACT.name}</div>
      <div className="mt-1 text-white/75 text-[0.88rem] leading-snug">{CONTACT.designation}</div>
      <div className="mt-3 space-y-1 text-[0.88rem]">
        <div>
          <span className="text-white/60">Mobile: </span>
          <a href={`tel:${CONTACT.tel}`} className="hover:underline">{CONTACT.mobile}</a>
        </div>
        <div className="break-all">
          <span className="text-white/60">Email: </span>
          <a href={`mailto:${CONTACT.email}`} className="hover:underline">{CONTACT.email}</a>
        </div>
      </div>
    </div>
  );
}

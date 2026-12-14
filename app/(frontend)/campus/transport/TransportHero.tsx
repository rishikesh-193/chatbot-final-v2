'use client';

import PageHeader from '@/components/PageHeader';

export default function TransportHero() {
  return (
    <PageHeader
      variant="navy"
      tone="dark"
      eyebrow="Campus Transport"
      title="College Bus Routes"
      italic="27 routes, Hyderabad to Dundigal"
      dek="Institute-operated bus services connecting Hyderabad, Secunderabad and Sangareddy to the MLRIT campus at Dundigal. Find the bus that passes your area, preview its path on the map and call the route incharge directly."
      crumbs={[
        { label: 'Home', href: '/' },
        { label: 'Campus', href: '/campus' },
        { label: 'Transport' },
      ]}
    />
  );
}

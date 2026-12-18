'use client';

import { useMemo, useState } from 'react';
import ArticleImage from '@/components/ArticleImage';
import { APPROVED_CHRONICLES_CATEGORIES, type ChroniclesCategory } from '@/lib/chronicles/categories';
import type { Story } from '@/lib/chronicles';

export default function ChroniclesIssueGrid({
  id,
  title,
  trail,
  stories,
  emptyNotice,
  hideWhenEmpty = false,
}: {
  id?: string;
  title: string;
  trail?: string;
  stories: Story[];
  emptyNotice?: string;
  hideWhenEmpty?: boolean;
}) {
  const [selectedCategory, setSelectedCategory] = useState<'All' | ChroniclesCategory>('All');

  const availableCategories = useMemo(() => {
    const present = new Set(stories.map((s) => s.section));
    return APPROVED_CHRONICLES_CATEGORIES.filter((cat) => present.has(cat));
  }, [stories]);

  const visibleStories = useMemo(() => {
    if (selectedCategory === 'All') return stories;
    return stories.filter((s) => s.section === selectedCategory);
  }, [stories, selectedCategory]);

  if (hideWhenEmpty && stories.length === 0) {
    return null;
  }

  const colCount =
    visibleStories.length === 1
      ? 1
      : visibleStories.length === 2
        ? 2
        : visibleStories.length === 3 || visibleStories.length === 6
          ? 3
          : 4;

  const gridClass =
    colCount === 1
      ? 'grid grid-cols-1 gap-5 pb-6 md:pb-8'
      : colCount === 2
        ? 'grid grid-cols-1 sm:grid-cols-2 gap-6 md:gap-0 pb-6 md:pb-8'
        : colCount === 3
          ? 'grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6 md:gap-0 pb-6 md:pb-8'
          : 'grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5 md:gap-0 pb-6 md:pb-8';

  const cardCellClass = (index: number) => {
    if (colCount === 1) return 'min-w-0';
    if (colCount === 2) {
      return `min-w-0 pb-5 sm:pb-0 sm:px-5 first:sm:pl-0 ${
        index % 2 === 0 ? 'sm:border-r sm:border-black/15' : 'sm:pr-0'
      } ${index >= 2 ? 'sm:mt-7 sm:pt-7 sm:border-t sm:border-t-black/15' : ''}`;
    }
    if (colCount === 3) {
      return `min-w-0 pb-5 lg:pb-0 lg:px-5 first:lg:pl-0 lg:border-r lg:border-black/15 lg:[&:nth-child(3n)]:border-r-0 lg:[&:nth-child(3n)]:pr-0 lg:[&:nth-child(3n+1)]:pl-0 ${
        index >= 3 ? 'lg:mt-8 lg:pt-8 lg:border-t lg:border-t-black/15' : ''
      }`;
    }
    return `min-w-0 pb-5 md:pb-0 lg:px-4 first:lg:pl-0 lg:border-r lg:border-black/15 lg:[&:nth-child(4n)]:border-r-0 lg:[&:nth-child(4n)]:pr-0 lg:[&:nth-child(4n+1)]:pl-0 ${
      index >= 4 ? 'lg:mt-8 lg:pt-8 lg:border-t lg:border-t-black/15' : ''
    }`;
  };

  return (
    <section id={id} className="border-b-2 border-black scroll-mt-32">
      <div className="flex items-center gap-4 pt-5 md:pt-8 pb-4">
        <h2 className="font-display font-black text-3xl md:text-4xl tracking-tight uppercase">{title}</h2>
        <div className="flex-1 border-t-2 border-black" />
        {trail && (
          <span className="font-mono uppercase tracking-[0.15em] text-[0.65rem] text-black/70 whitespace-nowrap hidden md:block">
            {trail}
          </span>
        )}
      </div>

      {stories.length === 0 ? (
        <p className="font-display text-sm leading-relaxed text-black/70 pb-6 md:pb-8">
          {emptyNotice || 'No additional verified stories fall within the active editorial window.'}
        </p>
      ) : (
        <>
          {availableCategories.length > 0 && (
            <div
              className="flex flex-wrap items-center gap-2 pb-5 max-w-full"
              role="tablist"
              aria-label="Filter stories by category"
            >
              <button
                type="button"
                role="tab"
                aria-selected={selectedCategory === 'All'}
                onClick={() => setSelectedCategory('All')}
                className={`px-3 py-1.5 font-mono uppercase tracking-[0.12em] text-[0.65rem] border transition-colors ${
                  selectedCategory === 'All'
                    ? 'bg-black text-white border-black'
                    : 'bg-white text-black/80 border-black/25 hover:border-black'
                }`}
              >
                All ({stories.length})
              </button>
              {availableCategories.map((cat) => {
                const count = stories.filter((s) => s.section === cat).length;
                const active = selectedCategory === cat;
                return (
                  <button
                    key={cat}
                    type="button"
                    role="tab"
                    aria-selected={active}
                    onClick={() => setSelectedCategory(cat)}
                    className={`px-3 py-1.5 font-mono uppercase tracking-[0.12em] text-[0.65rem] border transition-colors ${
                      active
                        ? 'bg-black text-white border-black'
                        : 'bg-white text-black/80 border-black/25 hover:border-black'
                    }`}
                  >
                    {cat} ({count})
                  </button>
                );
              })}
            </div>
          )}

          <div className={gridClass}>
            {visibleStories.map((s, i) => {
              const snippet = s.briefDek || s.dek || '';
              if (colCount === 1) {
                return (
                  <div key={`${s.href}-${i}`} className={cardCellClass(i)}>
                    <a
                      href={s.href}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="grid grid-cols-1 md:grid-cols-12 gap-5 items-center group"
                    >
                      {s.img && (
                        <div className="md:col-span-4">
                          <ArticleImage
                            src={s.img}
                            alt={s.title}
                            wrapperClassName="overflow-hidden"
                            className="w-full aspect-[16/10] object-cover group-hover:scale-[1.02] transition-transform duration-500"
                          />
                        </div>
                      )}
                      <div className={s.img ? 'md:col-span-8 min-w-0' : 'md:col-span-12 min-w-0'}>
                        <span className="font-mono font-bold uppercase tracking-[0.15em] text-[0.65rem] text-primary block mb-1.5">
                          {s.section}
                        </span>
                        <h4 className="font-display font-bold text-2xl leading-[1.15] mb-2 group-hover:underline underline-offset-2">
                          {s.title}
                        </h4>
                        {snippet && (
                          <p className="font-display text-sm leading-relaxed text-black/75 mb-2.5">{snippet}</p>
                        )}
                        <p className="font-mono uppercase tracking-[0.15em] text-[0.6rem] text-black/70">{s.meta}</p>
                      </div>
                    </a>
                  </div>
                );
              }

              return (
                <div key={`${s.href}-${i}`} className={cardCellClass(i)}>
                  <a href={s.href} target="_blank" rel="noopener noreferrer" className="flex flex-col h-full group min-w-0">
                    {s.img && (
                      <ArticleImage
                        src={s.img}
                        alt={s.title}
                        wrapperClassName="overflow-hidden mb-3"
                        className="w-full aspect-[16/10] object-cover group-hover:scale-[1.02] transition-transform duration-500"
                      />
                    )}
                    <span className="font-mono font-bold uppercase tracking-[0.15em] text-[0.65rem] text-primary mb-1.5">
                      {s.section}
                    </span>
                    <h4 className="font-display font-bold text-base leading-[1.2] mb-2 group-hover:underline underline-offset-2">
                      {s.title}
                    </h4>
                    {snippet && (
                      <p className="font-display text-[0.84rem] leading-relaxed text-black/75 mb-2.5">{snippet}</p>
                    )}
                    <p className="font-mono uppercase tracking-[0.12em] text-[0.6rem] text-black/65 mt-auto">{s.meta}</p>
                  </a>
                </div>
              );
            })}
          </div>
        </>
      )}
    </section>
  );
}

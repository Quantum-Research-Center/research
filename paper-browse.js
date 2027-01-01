(() => {
  const entries = [...document.querySelectorAll('#articles .news-item')];
  const search = document.getElementById('news-search');
  const topic = document.getElementById('news-topic');
  const papersRoot = document.getElementById('articles').dataset.papersRoot;
  const earlier = document.getElementById('earlier-results');
  const earlierList = document.getElementById('earlier-list');
  const EARLIER_LIMIT = 100;
  let index = null;
  // Search text per paper. The page text is a fallback until index.json loads
  // (or when it cannot, e.g. opened from disk); the index adds technique names
  // and the papers that are not listed on this page.
  const searchText = new Map(entries.map(entry => [entry.dataset.paperId, entry.textContent.toLowerCase()]));

  const requested = new URLSearchParams(location.search).get('topic');
  if ([...topic.options].some(option => option.value === requested)) topic.value = requested;

  function filter() {
    let count = 0;
    const query = search.value.trim().toLowerCase();
    for (const entry of entries) {
      entry.hidden = !(searchText.get(entry.dataset.paperId).includes(query) && (topic.value === 'all' || topic.value === entry.dataset.topic));
      if (!entry.hidden) count++;
    }
    const others = index && (query || topic.value !== 'all') ? index.papers.filter(paper => !searchText.has(paper.id)
      && (topic.value === 'all' || topic.value === paper.topic) && paperText(paper).includes(query)) : [];
    showEarlier(others);
    const matches = count + others.length;
    const total = index ? index.papers.length : entries.length;
    document.getElementById('news-count').textContent = matches ? `${matches} of ${total} papers` : 'No matching papers. Try another search or research area.';
  }

  function paperText(paper) {
    return [paper.title, paper.authors, paper.problem, paper.result, paper.words, ...paper.techniques].join(' ').toLowerCase();
  }

  function showEarlier(papers) {
    // The same item as scripts/paper_lists.py writes.
    earlierList.replaceChildren(...papers.slice(0, EARLIER_LIMIT).map(paper => {
      const entry = document.createElement('li');
      entry.className = 'news-item';
      const add = (tag, cls, text) => {
        const element = document.createElement(tag);
        if (cls) element.className = cls;
        element.textContent = text;
        entry.append(element);
        return element;
      };
      const area = [...topic.options].find(option => option.value === paper.topic);
      const day = new Date(paper.approved_on + 'T00:00:00').toLocaleDateString('en-GB', {day: 'numeric', month: 'long', year: 'numeric'});
      add('p', 'story-label', `${area ? area.text : 'Paper'} · ${day}`);
      const link = document.createElement('a');
      link.href = papersRoot + paper.url;
      link.textContent = paper.title;
      add('h3', '', '').append(link);
      add('p', 'story-summary', paper.problem);
      add('p', 'paper-authors', paper.authors);
      return entry;
    }));
    document.getElementById('earlier-note').textContent = papers.length > EARLIER_LIMIT
      ? `Showing the first ${EARLIER_LIMIT} of ${papers.length} further matches. Refine the search to narrow them.` : '';
    earlier.hidden = !papers.length;
    if (papers.length && window.MathJax && MathJax.typesetPromise) MathJax.typesetPromise([earlierList]).catch(() => {});
  }

  // The index grows with the archive, so fetch it only once a reader searches or filters.
  let loading = false;
  function loadIndex() {
    if (loading) return;
    loading = true;
    fetch(papersRoot + 'index.json').then(response => response.ok ? response.json() : null).then(loaded => {
      if (!loaded) return;
      index = loaded;
      for (const paper of index.papers) if (searchText.has(paper.id)) searchText.set(paper.id, paperText(paper));
      filter();
    }).catch(() => {});
  }

  search.addEventListener('focus', loadIndex);
  search.addEventListener('input', () => { loadIndex(); filter(); });
  topic.addEventListener('change', () => {
    loadIndex();
    const url = new URL(location.href);
    if (topic.value === 'all') url.searchParams.delete('topic'); else url.searchParams.set('topic', topic.value);
    history.replaceState(null, '', url);
    filter();
  });
  document.getElementById('news-filters').hidden = false;
  filter();
  if (topic.value !== 'all') loadIndex();

  // The review page is unlisted; link to it only when served by the local editor.
  if (['127.0.0.1', 'localhost'].includes(location.hostname)) {
    fetch('/api/paper-editor', {cache: 'no-store'}).then(response => {
      if (!response.ok) return;
      const link = document.createElement('a');
      link.href = papersRoot + 'review.html'; link.textContent = 'Review & approve';
      document.querySelector('.editorial-intro').append(link);
    }).catch(() => {});
  }
})();

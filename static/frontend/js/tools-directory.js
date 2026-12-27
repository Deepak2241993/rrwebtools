(() => {
  const root = document.getElementById('tools-directory');
  if (!root) return;
  const search = root.querySelector('#tools-search');
  const buttons = [...root.querySelectorAll('.tools-tabs button')];
  const cards = [...root.querySelectorAll('.directory-card')];
  const count = root.querySelector('#tools-count');
  const empty = root.querySelector('#tools-empty');
  let category = 'websecurity';
  const normalize = value => value.toLowerCase().trim();
  function update() {
    const query = normalize(search.value);
    let visible = 0;
    cards.forEach(card => {
      const match = (category === 'all' || card.dataset.category === category) &&
        (!query || normalize(card.textContent).includes(query));
      card.hidden = !match;
      if (match) visible++;
    });
    count.textContent = visible + (visible === 1 ? ' tool found' : ' tools found');
    empty.hidden = visible !== 0;
    buttons.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.category === category)));
  }
  buttons.forEach(button => button.addEventListener('click', () => {
    category = button.dataset.category;
    update();
  }));
  search.addEventListener('input', update);
  update();
})();

// A classic script in <head>: it sets the theme on <html> before the body paints, so the page never flashes.
(() => {
  const KEY = 'factory-theme'
  const root = document.documentElement

  // The stored choice, or null when there is none or storage is blocked.
  function stored() {
    try {
      const value = localStorage.getItem(KEY)
      return value === 'light' || value === 'dark' ? value : null
    } catch {
      return null
    }
  }

  // The toggle is named for the theme it switches to.
  function name(button) {
    const text = root.dataset.theme === 'light' ? 'Switch to dark theme' : 'Switch to light theme'
    button.setAttribute('aria-label', text)
    button.title = text
  }

  function choose() {
    root.dataset.theme = stored() || (matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark')
  }

  choose()

  document.addEventListener('DOMContentLoaded', () => {
    const button = document.getElementById('theme-toggle')
    name(button)
    // A page restored by Back runs no script, so it takes the choice stored since it was left.
    addEventListener('pageshow', (event) => {
      if (event.persisted) {
        choose()
        name(button)
      }
    })
    button.addEventListener('click', () => {
      root.dataset.theme = root.dataset.theme === 'light' ? 'dark' : 'light'
      name(button)
      try {
        localStorage.setItem(KEY, root.dataset.theme)
      } catch {
        // Blocked storage: the choice lasts until the page reloads.
      }
    })
  })
})()

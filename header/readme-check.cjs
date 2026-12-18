// Load the README's header markup (as GitHub's renderer returns it) in Chromium at desktop and
// phone widths, with and without reduced motion, and report which file each case shows.
// Usage: node readme-check.cjs <out dir>
const fs = require('fs')
const path = require('path')
const home = process.env.HOME
const { chromium } = require(home + '/.cache/aselori-playwright/node_modules/playwright')
const exe = home + '/.cache/ms-playwright/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell'
const root = path.resolve(__dirname, '..')

;(async () => {
  const dir = process.argv[2]
  const md = fs.readFileSync(root + '/README.md', 'utf8')
  // GitHub's profile column is at most about 830 px wide; on phones it fills the screen.
  const html = `<!DOCTYPE html><base href="file://${root}/"><style>body{margin:0;background:#0d1117;color:#e6edf3;font:14px sans-serif}main{max-width:830px;margin:16px auto;padding:0 16px}img{max-width:100%}</style><main>${md}</main>`
  fs.writeFileSync(dir + '/readme.html', html)
  const browser = await chromium.launch({ executablePath: exe })
  for (const [name, width, reduced] of [['desktop', 1280, 'no-preference'], ['phone', 390, 'no-preference'],
                                         ['desktop-still', 1280, 'reduce'], ['phone-still', 390, 'reduce']]) {
    const page = await browser.newPage({ viewport: { width, height: 900 }, reducedMotion: reduced,
                                         deviceScaleFactor: width < 600 ? 3 : 1 })
    const errors = []
    page.on('requestfailed', r => errors.push('failed ' + r.url()))
    await page.goto('file://' + path.resolve(dir, 'readme.html'))
    await page.waitForFunction(() => document.querySelector('img').complete)
    await page.waitForTimeout(name.endsWith('still') ? 500 : 12500)
    const r = await page.evaluate(() => {
      const i = document.querySelector('img')
      return [i.currentSrc.split('/').pop(), i.naturalWidth, i.naturalHeight, i.clientWidth]
    })
    await page.locator('img').screenshot({ path: `${dir}/${name}.png` })
    console.log(name, r.join(' '), errors.length ? errors.join(' ') : 'ok')
    await page.close()
  }
  await browser.close()
})()

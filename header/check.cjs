// Play the preview in Chromium: no page errors, the image loads, screenshots at a few moments.
// Usage: node check.cjs <out dir>
const path = require('path')
const home = process.env.HOME
const { chromium } = require(home + '/.cache/aselori-playwright/node_modules/playwright')
const exe = home + '/.cache/ms-playwright/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell'

;(async () => {
  const dir = process.argv[2]
  const browser = await chromium.launch({ executablePath: exe })
  const page = await browser.newPage({ viewport: { width: 900, height: 640 } })
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  page.on('console', m => m.type() === 'error' && errors.push(m.text()))
  page.on('requestfailed', r => errors.push('failed ' + r.url()))
  await page.goto('file://' + path.resolve(__dirname, 'preview.html'))
  await page.waitForFunction(() => document.querySelector('img').complete)
  const size = await page.evaluate(() => {
    const i = document.querySelector('img'); return [i.naturalWidth, i.naturalHeight, i.clientWidth]
  })
  console.log('image', size.join(' x '))
  let last = 0
  for (const t of [1500, 4000, 9000, 13000, 20000]) {
    await page.waitForTimeout(t - last); last = t
    await page.locator('img').screenshot({ path: `${dir}/chromium-${t / 1000}s.png` })
  }
  console.log(errors.length ? 'ERRORS\n' + errors.join('\n') : 'no errors')
  await browser.close()
})()

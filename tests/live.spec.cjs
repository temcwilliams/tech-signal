const {test,expect}=require('@playwright/test');
test('public news reading experience',async({page,request})=>{
 const errors=[];const consoleErrors=[];
 page.on('pageerror',e=>errors.push(e.message));
 page.on('console',m=>{if(m.type()==='error')consoleErrors.push(m.text())});
 const response=await request.get('/editions.json');expect(response.ok()).toBeTruthy();
 const editions=await response.json();expect(editions.length).toBeGreaterThan(0);
 const stories=editions.flatMap(e=>e.stories);expect(stories.length).toBeGreaterThan(0);
 const root=await request.get('/');expect(root.ok()).toBeTruthy();
 if((process.env.BASE_URL||'').startsWith('https://')){
  expect(root.headers()['strict-transport-security']).toContain('max-age=');
  expect(root.headers()['x-content-type-options']).toBe('nosniff');
 }
 const css=await request.get('/site.css');expect(css.ok()).toBeTruthy();expect(css.headers()['content-type']).toContain('text/css');
 const js=await request.get('/site.js');expect(js.ok()).toBeTruthy();expect(js.headers()['content-type']).toMatch(/javascript/);
 const icon=await request.get('/favicon.svg');expect(icon.ok()).toBeTruthy();expect(icon.headers()['content-type']).toContain('image/svg+xml');
 await page.goto('/');
 await expect(page.locator('meta[http-equiv="Content-Security-Policy"]')).toHaveAttribute('content',/script-src 'self'/);
 await expect(page.locator('meta[name="referrer"]')).toHaveAttribute('content','no-referrer');
 await expect(page.locator('style')).toHaveCount(0);await expect(page.locator('script:not([src])')).toHaveCount(0);
 await expect(page.locator('article').first()).toBeVisible();
 await expect(page.locator('#status')).toContainText('Latest edition:');
 await expect(page.locator('article')).toHaveCount(stories.length);
 const first=stories[0];await page.locator('#search').fill(first.title);
 await expect(page.locator('article h2').first()).toHaveText(first.title);
 await page.locator('#search').fill('no-match-8c13d4e7');await expect(page.locator('article')).toHaveCount(0);
 await page.locator('#search').clear();await expect(page.locator('article')).toHaveCount(stories.length);
 const cat=first.category;await page.locator('#categories').getByRole('button',{name:cat,exact:true}).click();
 await expect(page.locator('article')).toHaveCount(stories.filter(s=>s.category===cat).length);
 await page.locator('#categories').getByRole('button',{name:'All',exact:true}).click();
 const before=await page.locator('html').getAttribute('data-theme');await page.locator('#theme').click();
 const after=before==='dark'?'light':'dark';await expect(page.locator('html')).toHaveAttribute('data-theme',after);
 await page.reload();await expect(page.locator('html')).toHaveAttribute('data-theme',after);
 await expect(page.locator('article').first()).toBeVisible();
 const links=page.locator('article .sources a');expect(await links.count()).toBeGreaterThan(0);
 for(const link of await links.all()){expect(await link.getAttribute('href')).toMatch(/^https:\/\//);expect(await link.getAttribute('target')).toBe('_blank');expect(await link.getAttribute('rel')).toBe('noopener noreferrer');}
 expect(await page.evaluate(()=>Math.max(document.body.scrollWidth,document.documentElement.scrollWidth)<=window.innerWidth+1)).toBeTruthy();
 expect(errors).toEqual([]);
 expect(consoleErrors).toEqual([]);
});

const {test,expect}=require('@playwright/test');
test('public news reading experience',async({page,request})=>{
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 const response=await request.get('/editions.json');expect(response.ok()).toBeTruthy();
 const editions=await response.json();expect(editions.length).toBeGreaterThan(0);
 const stories=editions.flatMap(e=>e.stories);expect(stories.length).toBeGreaterThan(0);
 await page.goto('/');await expect(page.locator('article').first()).toBeVisible();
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
 for(const link of await links.all()){expect(await link.getAttribute('href')).toMatch(/^https:\/\//);expect(await link.getAttribute('target')).toBe('_blank');}
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth+1)).toBeTruthy();
 expect(errors).toEqual([]);
});

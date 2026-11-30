const {defineConfig,devices}=require('@playwright/test');
module.exports=defineConfig({
 testDir:'./tests',timeout:60000,retries:1,workers:2,reporter:[['list'],['html',{open:'never'}]],
 use:{baseURL:process.env.BASE_URL||'https://tech-signal.onrender.com',trace:'retain-on-failure',screenshot:'only-on-failure'},
 projects:[
 {name:'Desktop Chrome',use:{...devices['Desktop Chrome']}},
 {name:'Desktop Firefox',use:{...devices['Desktop Firefox']}},
 {name:'Desktop WebKit',use:{...devices['Desktop Safari']}},
 {name:'iPhone',use:{...devices['iPhone 13']}},
 {name:'Android',use:{...devices['Pixel 7']}},
 {name:'iPad',use:{...devices['iPad Mini']}}
 ]});

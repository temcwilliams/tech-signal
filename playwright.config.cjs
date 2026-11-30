const {defineConfig,devices}=require('@playwright/test');
const chromiumExecutable=process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE;
module.exports=defineConfig({
 testDir:'./tests',timeout:60000,expect:{timeout:10000},retries:1,workers:2,reporter:[['list'],['html',{open:'never'}]],
 use:{baseURL:process.env.BASE_URL||'http://127.0.0.1:4173',trace:'retain-on-failure',screenshot:'only-on-failure'},
 projects:[
 {name:'Desktop Chrome',use:{...devices['Desktop Chrome'],launchOptions:chromiumExecutable?{executablePath:chromiumExecutable}:{}}},
 {name:'Desktop Firefox',use:{...devices['Desktop Firefox']}},
 {name:'Desktop WebKit',use:{...devices['Desktop Safari']}},
 {name:'iPhone',use:{...devices['iPhone 13']}},
 {name:'Android',use:{...devices['Pixel 7'],launchOptions:chromiumExecutable?{executablePath:chromiumExecutable}:{}}},
 {name:'iPad',use:{...devices['iPad Mini']}}
 ]});

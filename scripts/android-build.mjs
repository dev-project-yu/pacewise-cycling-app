import {spawnSync} from 'node:child_process';
import {existsSync,readdirSync,readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {homedir} from 'node:os';
import path from 'node:path';
const mode=process.argv[2]==='release'?'Release':'Debug';
const localTools=path.resolve('.local/android-build');
const javaHomes=[process.env.JAVA_HOME,...(existsSync(localTools)?readdirSync(localTools).filter(name=>name.startsWith('jdk')).flatMap(name=>[path.join(localTools,name,'Contents/Home'),path.join(localTools,name)]):[]),path.join(homedir(),'Library/Java/JavaVirtualMachines/temurin-21.jdk/Contents/Home'),'/Applications/Android Studio.app/Contents/jbr/Contents/Home'];
const javaHome=javaHomes.filter(Boolean).find(home=>{
 const executable=path.join(home,'bin',process.platform==='win32'?'java.exe':'java');
 if(!existsSync(executable))return false;
 const result=spawnSync(executable,['-version'],{encoding:'utf8'});
 const version=Number((result.stderr+result.stdout).match(/version "(\d+)/)?.[1]);
 return result.status===0&&version>=21&&version<=24;
});
if(!javaHome){console.error('This project needs JDK 21 (Gradle 8.14 supports Java 21–24). Set JAVA_HOME to a compatible JDK. Android Studio JDK 25 is not compatible.');process.exit(1);}
const propertiesFile='android/local.properties';
const configuredSDK=existsSync(propertiesFile)?readFileSync(propertiesFile,'utf8').match(/^sdk\.dir=(.+)$/m)?.[1]?.trim().replace(/\\:/g,':').replace(/\\\\/g,'\\'):null;
const sdk=[process.env.ANDROID_HOME,process.env.ANDROID_SDK_ROOT,configuredSDK,path.join(homedir(),'Library/Android/sdk'),'/Users/Shared/Android/sdk',process.env.LOCALAPPDATA&&path.join(process.env.LOCALAPPDATA,'Android/Sdk'),path.join(homedir(),'Android/Sdk')].filter(Boolean).find(dir=>existsSync(path.join(dir,'platforms')));
if(!sdk){console.error('Android SDK not found. Set ANDROID_HOME or android/local.properties sdk.dir.');process.exit(1);}
const compileSDK=readFileSync('android/variables.gradle','utf8').match(/compileSdkVersion\s*=\s*(\d+)/)?.[1];
if(!existsSync(path.join(sdk,'platforms','android-'+compileSDK))){console.error(`Install Android SDK Platform ${compileSDK} into ${sdk}. A newer platform alone does not supply this compileSdk.`);process.exit(1);}
const sdkProperty=sdk.replace(/\\/g,'\\\\').replace(/:/g,'\\:');
let properties=existsSync(propertiesFile)?readFileSync(propertiesFile,'utf8'):'';
properties=/^sdk\.dir=.*$/m.test(properties)?properties.replace(/^sdk\.dir=.*$/m,`sdk.dir=${sdkProperty}`):properties+`\nsdk.dir=${sdkProperty}\n`;
writeFileSync(propertiesFile,properties);
const gradleHome=process.env.GRADLE_USER_HOME||path.join(localTools,'gradle');mkdirSync(gradleHome,{recursive:true});
console.log(`JDK: ${javaHome}\nSDK: ${sdk}\ncompileSdk: ${compileSDK}\nGradle cache: ${gradleHome}`);
const result=spawnSync(process.platform==='win32'?'gradlew.bat':'./gradlew',[`assemble${mode}`],{cwd:'android',stdio:'inherit',shell:process.platform==='win32',env:{...process.env,JAVA_HOME:javaHome,ANDROID_HOME:sdk,ANDROID_SDK_ROOT:sdk,GRADLE_USER_HOME:gradleHome}});
if(result.error)console.error(result.error.message);
process.exit(result.status??1);

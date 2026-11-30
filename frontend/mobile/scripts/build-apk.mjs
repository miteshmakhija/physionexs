#!/usr/bin/env node
/**
 * Build an installable Android APK on this machine: `npm run apk`.
 *
 * 1. `expo prebuild` regenerates android/ from app.json (it isn't committed).
 * 2. Gradle builds the release APK with the JS bundle inside, talking to API_URL (default: the live API).
 * 3. The APK is copied to dist/Physionexs-<version>.apk.
 *
 * Needs JDK 17 (JAVA_HOME) and the Android SDK (ANDROID_HOME). It's signed with the Play upload key when
 * PHYSIONEXS_UPLOAD_* is set in ~/.gradle/gradle.properties (plugins/withReleaseSigning.js), otherwise with the
 * debug key: fine for installing and testing, not for the Play Store.
 *
 *   npm run apk                                   # live API
 *   API_URL=http://192.168.1.10:8000 npm run apk  # a local backend on your network
 */
import { execSync } from 'node:child_process'
import { copyFileSync, mkdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

const root = join(import.meta.dirname, '..')
const { expo } = JSON.parse(readFileSync(join(root, 'app.json'), 'utf8'))
const api = process.env.API_URL || 'https://physionexs-api.vercel.app'
const env = { ...process.env, EXPO_PUBLIC_API_URL: api, CI: '1' }
const run = (cmd, cwd = root) => execSync(cmd, { cwd, env, stdio: 'inherit' })

console.log(`Building Physionexs ${expo.version} (${expo.android.versionCode}) for ${api}`)
run('npx expo prebuild --platform android --clean --no-install')
// The generated gradle.properties allows 512 MB of Metaspace, which runs out on a release build (KSP + lint).
const gradle = `assembleRelease --max-workers=4 "-Dorg.gradle.jvmargs=-Xmx4g -XX:MaxMetaspaceSize=1536m -Dfile.encoding=UTF-8"`
run(`${process.platform === 'win32' ? '.\\gradlew.bat' : './gradlew'} ${gradle}`, join(root, 'android'))

const out = join(root, 'dist', `Physionexs-${expo.version}.apk`)
mkdirSync(join(root, 'dist'), { recursive: true })
copyFileSync(join(root, 'android', 'app', 'build', 'outputs', 'apk', 'release', 'app-release.apk'), out)
console.log(`\nAPK: ${out}`)

param(
    [string]$Sdk = $env:ANDROID_HOME,
    [string]$Jdk = $env:JAVA_HOME
)
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$tools = Join-Path $Sdk "build-tools\34.0.0"
if (-not (Test-Path $tools)) { $tools = Join-Path $Sdk "android-14" }
$platform = Join-Path $Sdk "platforms\android-35\android.jar"
if (-not (Test-Path $platform)) { $platform = Join-Path $Sdk "android-35\android.jar" }
$out = Join-Path $root "build"
New-Item -ItemType Directory -Force -Path "$out\classes", "$out\dex", "$out\assets" | Out-Null
Copy-Item (Join-Path $root "..\index.html") "$out\assets\index.html" -Force

& "$tools\aapt2.exe" compile --dir "$root\res" -o "$out\resources.zip"
if ($LASTEXITCODE -ne 0) { throw "aapt2 compile failed" }
& "$tools\aapt2.exe" link -o "$out\base.apk" -I $platform --manifest "$root\AndroidManifest.xml" -A "$out\assets" --min-sdk-version 26 --target-sdk-version 34 --version-code 2 --version-name "0.1.1" "$out\resources.zip"
if ($LASTEXITCODE -ne 0) { throw "aapt2 link failed" }
& "$Jdk\bin\javac.exe" -encoding UTF-8 -source 8 -target 8 -nowarn -bootclasspath "$platform;$tools\core-lambda-stubs.jar" -d "$out\classes" "$root\MainActivity.java"
if ($LASTEXITCODE -ne 0) { throw "javac failed" }
$classes = Get-ChildItem "$out\classes" -Recurse -Filter *.class | ForEach-Object { $_.FullName }
& "$Jdk\bin\java.exe" -cp "$tools\lib\d8.jar" com.android.tools.r8.D8 --lib $platform --min-api 26 --output "$out\dex" @classes
if ($LASTEXITCODE -ne 0) { throw "d8 failed" }

Add-Type -AssemblyName System.IO.Compression.FileSystem
Copy-Item "$out\base.apk" "$out\withdex.apk" -Force
$zip = [System.IO.Compression.ZipFile]::Open("$out\withdex.apk", 'Update')
try {
    [System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, "$out\dex\classes.dex", "classes.dex", 'Optimal') | Out-Null
} finally { $zip.Dispose() }
& "$tools\zipalign.exe" -f 4 "$out\withdex.apk" "$out\aligned.apk"
if ($LASTEXITCODE -ne 0) { throw "zipalign failed" }
$key = "$out\debug.keystore"
if (-not (Test-Path $key)) {
    & "$Jdk\bin\keytool.exe" -genkeypair -keystore $key -storepass android -keypass android -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=MatryoshkaAI Debug,O=FreakStudio,C=CN"
    if ($LASTEXITCODE -ne 0) { throw "keytool failed" }
}
& "$Jdk\bin\java.exe" -jar "$tools\lib\apksigner.jar" sign --ks $key --ks-pass pass:android --key-pass pass:android --out "$out\MatryoshkaAI-test.apk" "$out\aligned.apk"
if ($LASTEXITCODE -ne 0) { throw "APK signing failed" }
& "$Jdk\bin\java.exe" -jar "$tools\lib\apksigner.jar" verify "$out\MatryoshkaAI-test.apk"
if ($LASTEXITCODE -ne 0) { throw "APK signature verification failed" }
Get-Item "$out\MatryoshkaAI-test.apk" | Select-Object FullName, Length

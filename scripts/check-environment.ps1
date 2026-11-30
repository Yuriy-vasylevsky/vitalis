$ErrorActionPreference = 'Stop'
python --version
if ($LASTEXITCODE -ne 0) { throw 'Python check failed.' }
python -m pip --version
if ($LASTEXITCODE -ne 0) { throw 'pip check failed.' }
node --version
if ($LASTEXITCODE -ne 0) { throw 'Node check failed.' }
npm.cmd --version
if ($LASTEXITCODE -ne 0) { throw 'npm check failed.' }
git --version
if ($LASTEXITCODE -ne 0) { throw 'Git check failed.' }

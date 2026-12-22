# Suggested fix for bug #10: Cannot read properties of null (reading 'rate')

**Affected file:** `demo-app/index.html`

## Explanation

The error happens when the click handler tries to access the 'rate' property of a value that is null. This usually means the element or object you expect to exist was not found or not initialized before the handler runs.

## Suggested code fix

```
document.querySelector('#myButton').addEventListener('click', () => {\n  const data = getData(); // replace with your actual data source\n  if (!data) {\n    console.error('Data is null – cannot read rate');\n    return;\n  }\n  const rate = data.rate;\n  // continue with logic that uses rate\n});
```

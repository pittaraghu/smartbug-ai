# Suggested fix for bug #6: Booking failed: ReferenceError: roomTaxRate is not defined

**Affected file:** `demo-app/index.html`

## Explanation

The booking function tries to use a variable named roomTaxRate that hasn't been declared or imported, causing a ReferenceError when the button is clicked.

## Suggested code fix

```
// Define roomTaxRate before using it\nconst roomTaxRate = 0.10; // example 10% tax\n\n// Example booking function\nfunction bookRoom() {\n  const basePrice = 200;\n  const tax = basePrice * roomTaxRate;\n  const total = basePrice + tax;\n  console.log(`Total price: $${total}`);\n}\n\ndocument.querySelector('#bookBtn').addEventListener('click', bookRoom);
```

# Suggested fix for bug #3: Checkout failed: ReferenceError: cartTotal is not defined

**Affected file:** `demo-app/index.html`

## Explanation

The checkout button’s click handler tries to use a variable named cartTotal that hasn’t been declared or is out of scope, causing a ReferenceError.

## Suggested code fix

```
// Define cartTotal before using it
const cartItems = [...]; // assume this array exists
const cartTotal = cartItems.reduce((sum, item) => sum + item.price * item.quantity, 0);

// Then use cartTotal in the checkout handler
checkoutButton.addEventListener('click', () => {
  // use cartTotal here
});
```

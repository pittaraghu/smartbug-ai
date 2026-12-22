# Suggested fix for bug #9: Checkout failed: Error: Checkout failed: payment service unavailable

**Affected file:** `demo-app/index.html`

## Explanation

The checkout button triggers a request to the payment service, but the service is currently unavailable, causing the checkout to fail.

## Suggested code fix

```
async function handleCheckout(){try{const response=await fetch('/api/checkout',{method:'POST'});if(!response.ok){if(response.status===503){alert('Payment service is currently unavailable. Please try again later.');return;}throw new Error(`Checkout failed: ${response.statusText}`);}const data=await response.json();/* proceed with payment */}catch(err){console.error(err);alert('An error occurred during checkout.');}}document.getElementById('checkoutBtn').addEventListener('click',handleCheckout);
```

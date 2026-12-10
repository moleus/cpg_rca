
### e29 Per-edge log evidence from CPG log-to-RPC anchors / RE2-OB (71.2 s)

| variant | top1 | 95% CI | top3 | MRR | macro top1 | d top1 vs base | +/- | sep AUROC | err |
|---|---:|---|---:|---:|---:|---:|---|---:|---:|
| metric_max_z | 0.922 | 0.83-0.99 | 0.989 | 0.955 | 0.922 | base |  | 0.99 | 0 |
| anchor_cpg | 0.139 | 0.07-0.22 | 0.344 | 0.328 | 0.139 | -0.783 [-0.87,-0.68] | 1/80 | 0.57 | 0 |
| text_mention | 0.122 | 0.04-0.21 | 0.344 | 0.302 | 0.122 | -0.800 [-0.89,-0.69] | 2/75 | 0.59 | 0 |
| caller_log_graph | 0.117 | 0.11-0.12 | 0.350 | 0.324 | 0.117 | -0.806 [-0.87,-0.73] | 7/83 | 0.50 | 0 |
| anchor_perm1 | 0.144 | 0.08-0.21 | 0.433 | 0.355 | 0.144 | -0.778 [-0.87,-0.67] | 3/82 | 0.57 | 0 |
| anchor_perm2 | 0.100 | 0.05-0.16 | 0.289 | 0.294 | 0.100 | -0.822 [-0.91,-0.73] | 1/83 | 0.57 | 0 |
| anchor_perm3 | 0.072 | 0.02-0.13 | 0.206 | 0.238 | 0.072 | -0.850 [-0.94,-0.75] | 1/83 | 0.57 | 0 |

```json
{
 "scenario": "telemetry of the true root is hidden; labels build the scenario and score it",
 "anchors": [
  {
   "service": "checkoutservice",
   "prefix": "payment went through transaction_id",
   "targets": [
    "paymentservice"
   ]
  },
  {
   "service": "checkoutservice",
   "prefix": "failed to send order confirmation to",
   "targets": [
    "emailservice"
   ]
  },
  {
   "service": "checkoutservice",
   "prefix": "order confirmation email sent to",
   "targets": [
    "emailservice"
   ]
  },
  {
   "service": "frontend",
   "prefix": "env platform is either empty or invalid",
   "targets": [
    "cartservice",
    "currencyservice"
   ]
  },
  {
   "service": "frontend",
   "prefix": "failed to get product recommendations",
   "targets": [
    "productcatalogservice",
    "recommendationservice"
   ]
  },
  {
   "service": "frontend",
   "prefix": "failed to retrieve ads",
   "targets": [
    "adservice"
   ]
  }
 ],
 "root_counts": {
  "emailservice": 18,
  "recommendationservice": 18,
  "productcatalogservice": 18,
  "checkoutservice": 18,
  "currencyservice": 18
 },
 "roots_with_anchor": [
  "currencyservice",
  "emailservice",
  "productcatalogservice",
  "recommendationservice"
 ],
 "masked": {
  "metric_max_z": {
   "all": {
    "n": 90,
    "top1": 0.0,
    "top3": 0.0
   },
   "anchored_root": {
    "n": 72,
    "top1": 0.0,
    "top3": 0.0
   }
  },
  "anchor_cpg": {
   "all": {
    "n": 90,
    "top1": 0.1389,
    "top3": 0.3444
   },
   "anchored_root": {
    "n": 72,
    "top1": 0.1736,
    "top3": 0.4306
   }
  },
  "text_mention": {
   "all": {
    "n": 90,
    "top1": 0.1222,
    "top3": 0.3587
   },
   "anchored_root": {
    "n": 72,
    "top1": 0.1528,
    "top3": 0.4306
   }
  },
  "caller_log_graph": {
   "all": {
    "n": 90,
    "top1": 0.1166,
    "top3": 0.3497
   },
   "anchored_root": {
    "n": 72,
    "top1": 0.1171,
    "top3": 0.3512
   }
  },
  "anchor_perm1": {
   "all": {
    "n": 90,
    "top1": 0.2111,
    "top3": 0.5
   },
   "anchored_root": {
    "n": 72,
    "top1": 0.1389,
    "top3": 0.375
   }
  },
  "anchor_perm2": {
   "all": {
    "n": 90,
    "top1": 0.1,
    "top3": 0.3519
   },
   "anchored_root": {
    "n": 72,
    "top1": 0.125,
    "top3": 0.3611
   }
  },
  "anchor_perm3": {
   "all": {
    "n": 90,
    "top1": 0.0722,
    "top3": 0.2056
   },
   "anchored_root": {
    "n": 72,
    "top1": 0.0903,
    "top3": 0.2569
   }
  }
 }
}
```

### e29 Per-edge log evidence from CPG log-to-RPC anchors / RE3-OB (15.1 s)

| variant | top1 | 95% CI | top3 | MRR | macro top1 | d top1 vs base | +/- | sep AUROC | err |
|---|---:|---|---:|---:|---:|---:|---|---:|---:|
| metric_max_z | 0.800 | 0.50-1.00 | 0.950 | 0.863 | 0.500 | base |  | 1.00 | 0 |
| anchor_cpg | 0.800 | 0.50-1.00 | 0.840 | 0.844 | 0.500 | +0.000 [+0.00,+0.00] | 0/0 | 0.95 | 0 |
| text_mention | 0.500 | 0.20-0.80 | 0.533 | 0.573 | 0.250 | -0.300 [-0.60,+0.00] | 0/9 | 0.83 | 0 |
| caller_log_graph | 0.155 | 0.15-0.16 | 0.464 | 0.389 | 0.149 | -0.645 [-0.85,-0.35] | 6/24 | 0.50 | 0 |
| anchor_perm1 | 0.000 | 0.00-0.00 | 0.020 | 0.079 | 0.000 | -0.800 [-1.00,-0.50] | 0/24 | 0.95 | 0 |
| anchor_perm2 | 0.000 | 0.00-0.00 | 0.031 | 0.119 | 0.000 | -0.800 [-1.00,-0.50] | 0/24 | 0.95 | 0 |
| anchor_perm3 | 0.000 | 0.00-0.00 | 0.000 | 0.064 | 0.000 | -0.800 [-1.00,-0.50] | 0/24 | 0.95 | 0 |

```json
{
 "scenario": "telemetry of the true root is hidden; labels build the scenario and score it",
 "anchors": [
  {
   "service": "checkoutservice",
   "prefix": "payment went through transaction_id",
   "targets": [
    "paymentservice"
   ]
  },
  {
   "service": "checkoutservice",
   "prefix": "failed to send order confirmation to",
   "targets": [
    "emailservice"
   ]
  },
  {
   "service": "checkoutservice",
   "prefix": "order confirmation email sent to",
   "targets": [
    "emailservice"
   ]
  },
  {
   "service": "frontend",
   "prefix": "env platform is either empty or invalid",
   "targets": [
    "cartservice",
    "currencyservice"
   ]
  },
  {
   "service": "frontend",
   "prefix": "failed to get product recommendations",
   "targets": [
    "productcatalogservice",
    "recommendationservice"
   ]
  },
  {
   "service": "frontend",
   "prefix": "failed to retrieve ads",
   "targets": [
    "adservice"
   ]
  }
 ],
 "root_counts": {
  "emailservice": 15,
  "adservice": 9,
  "currencyservice": 3,
  "cartservice": 3
 },
 "roots_with_anchor": [
  "adservice",
  "cartservice",
  "currencyservice",
  "emailservice"
 ],
 "masked": {
  "metric_max_z": {
   "all": {
    "n": 30,
    "top1": 0.0,
    "top3": 0.0
   },
   "anchored_root": {
    "n": 30,
    "top1": 0.0,
    "top3": 0.0
   }
  },
  "anchor_cpg": {
   "all": {
    "n": 30,
    "top1": 0.8,
    "top3": 0.84
   },
   "anchored_root": {
    "n": 30,
    "top1": 0.8,
    "top3": 0.84
   }
  },
  "text_mention": {
   "all": {
    "n": 30,
    "top1": 0.5333,
    "top3": 0.6
   },
   "anchored_root": {
    "n": 30,
    "top1": 0.5333,
    "top3": 0.6
   }
  },
  "caller_log_graph": {
   "all": {
    "n": 30,
    "top1": 0.1548,
    "top3": 0.4643
   },
   "anchored_root": {
    "n": 30,
    "top1": 0.1548,
    "top3": 0.4643
   }
  },
  "anchor_perm1": {
   "all": {
    "n": 30,
    "top1": 0.0,
    "top3": 0.02
   },
   "anchored_root": {
    "n": 30,
    "top1": 0.0,
    "top3": 0.02
   }
  },
  "anchor_perm2": {
   "all": {
    "n": 30,
    "top1": 0.0,
    "top3": 0.0311
   },
   "anchored_root": {
    "n": 30,
    "top1": 0.0,
    "top3": 0.0311
   }
  },
  "anchor_perm3": {
   "all": {
    "n": 30,
    "top1": 0.0,
    "top3": 0.0
   },
   "anchored_root": {
    "n": 30,
    "top1": 0.0,
    "top3": 0.0
   }
  }
 }
}
```

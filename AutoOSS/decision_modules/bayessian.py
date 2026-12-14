from sklearn.gaussian_process import GaussianProcessClassifier
from sklearn.gaussian_process.kernels import RBF
from sklearn.preprocessing import LabelEncoder
import numpy as np


class BayessianMaker:
    def __init__(self):
        pass

    # Entropy-based uncertainty acquisition
    def entropy(self, probs):
        return -np.sum(probs * np.log(probs + 1e-9), axis=1)

    # def acquire_points(self, model, X_pool, n_samples):
    #     probs = model.predict_proba(X_pool)
    #     ent = self.entropy(probs)
    #     top_idxs = np.argsort(ent)[-n_samples:]
    #     return top_idxs

    def expected_improvement(self,probs, best_so_far, target_class=0):
        mu = probs[:, target_class]  # probability of target class (e.g., class 2)
        sigma = np.sqrt(mu * (1 - mu))  # estimate of uncertainty
        with np.errstate(divide='warn'):
            Z = (mu - best_so_far) / (sigma + 1e-6)
            ei = (mu - best_so_far) * norm.cdf(Z) + sigma * norm.pdf(Z)
            ei[sigma == 0.0] = 0.0
        return ei

    def acquire_points_ei(self, model, X_pool, X_labeled, target_class=0):
        probs = model.predict_proba(X_pool)
        best_so_far = np.max(model.predict_proba(X_labeled)[:, target_class]) # best probability of target class
        ei = self.expected_improvement(probs, best_so_far,target_class=target_class)
        top_idxs = np.argmax(ei)
        return top_idxs, probs

    # # Remove from pool
    # mask = np.ones(len(X_pool), dtype=bool)
    # mask[idx_labeled] = False
    # X_pool, y_pool = X_pool[mask], y_pool[mask]

    # for i in range(n_iter):
    #     # Train GP classifier
    #     kernel = 1.0 * RBF(length_scale=0.2)
    #     clf = GaussianProcessClassifier(kernel=kernel, multi_class='one_vs_rest')
    #     clf.fit(X_labeled, y_labeled)

    #     # Acquire new points with max entropy
    #     acq_idx, probs = acquire_points_ei(clf, X_pool, X_labeled, target_class=0)
    #     X_new, y_new = X_pool[acq_idx].reshape(1, -1), np.array([y_pool[acq_idx]])
    #     print('iteration:', i, 'y_new:', y_new)

    #     # Add new labeled points
    #     X_labeled = np.vstack([X_labeled, X_new])
    #     y_labeled = np.concatenate([y_labeled, y_new])

    #     # Remove acquired points from pool
    #     mask = np.ones(len(X_pool), dtype=bool)
    #     mask[acq_idx] = False
    #     X_pool, y_pool = X_pool[mask], y_pool[mask]

    #     print(f"Iter {i+1}: Sampled {X_new[0]}, Class = {y_new}, P(class {target_class}) ≈ {probs[acq_idx, target_class]:.3f}")
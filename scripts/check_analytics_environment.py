import sys

import numpy as np
import pandas as pd
import scipy
from scipy import stats


def main():

    # 1. 실행 환경 확인
    print("===== Python Environment =====")
    print("Python:", sys.version.split()[0])
    print("NumPy:", np.__version__)
    print("Pandas:", pd.__version__)
    print("SciPy:", scipy.__version__)

    # 2. 테스트용 가상 환율 데이터
    rates = np.array(
        [910, 915, 920, 925, 930],
        dtype=np.float64,
    )

    df = pd.DataFrame({
        "rate": rates,
    })

    # 3. 기술통계 분석
    print("\n===== Descriptive Statistics =====")

    mean = df["rate"].mean()
    median = df["rate"].median()
    variance = df["rate"].var(ddof=1)
    std = df["rate"].std(ddof=1)

    print("Count:", len(df))
    print("Mean:", mean)
    print("Median:", median)
    print("Variance:", variance)
    print("Standard Deviation:", std)

    # 4. 이동평균 계산
    df["ma3"] = df["rate"].rolling(
        window=3,
        min_periods=3,
    ).mean()

    # 5. 단순 수익률 및 로그 수익률
    df["return_pct"] = (
        df["rate"].pct_change(fill_method=None) * 100
    )

    df["log_return_pct"] = (
        np.log(df["rate"]).diff() * 100
    )

    print("\n===== Time Series Analysis =====")
    print(df.to_string(index=False))

    # 6. 분포 분석
    skewness = stats.skew(rates, bias=False)
    kurtosis = stats.kurtosis(
        rates,
        fisher=True,
        bias=False,
    )

    print("\n===== Distribution Analysis =====")
    print("Skewness:", skewness)
    print("Excess Kurtosis:", kurtosis)

    # 7. 계산 결과 검증
    np.testing.assert_allclose(mean, 920.0)
    np.testing.assert_allclose(median, 920.0)
    np.testing.assert_allclose(variance, 62.5)
    np.testing.assert_allclose(std, np.sqrt(62.5))

    np.testing.assert_allclose(
        df["ma3"].dropna().to_numpy(),
        [915.0, 920.0, 925.0],
    )

    np.testing.assert_allclose(
        df["return_pct"].iloc[1],
        (915 / 910 - 1) * 100,
    )

    np.testing.assert_allclose(
        df["log_return_pct"].iloc[1],
        np.log(915 / 910) * 100,
    )

    np.testing.assert_allclose(
        skewness, 0.0, atol=1e-10
    )

    np.testing.assert_allclose(kurtosis, -1.2)

    assert df["ma3"].isna().sum() == 2
    assert pd.isna(df["return_pct"].iloc[0])
    assert pd.isna(df["log_return_pct"].iloc[0])

    print("\nAnalytics environment check: SUCCESS")


if __name__ == "__main__":
    main()
import os
import pandas as pd
from flask import Flask, render_template, request
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
from sklearn.tree import DecisionTreeRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from flask import jsonify


df=None
global_data = {}

app = Flask(__name__)

UPLOAD_FOLDER = "uploads"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/upload", methods=["POST"])
def upload_file():
    file = request.files["dataset"]

    if file:
        filepath = os.path.join(app.config["UPLOAD_FOLDER"], file.filename)
        file.save(filepath)

        file_extension = file.filename.split(".")[-1].lower()

        global df
        if file_extension == "csv":
         df = pd.read_csv(filepath, encoding="latin1")
        elif file_extension in ["xlsx", "xls"]:
         df = pd.read_excel(filepath)
        else:
         return "Unsupported file format. Please upload CSV or XLSX."
     
        for col in df.columns:
            if "date" in col.lower():
                df[col] = pd.to_datetime(df[col], errors="coerce")
                df["Order_Year"] = df[col].dt.year
                df["Order_Month"] = df[col].dt.month
                df["Order_Day"] = df[col].dt.day
                break

        if "Order_Date" in df.columns:
            df["Order_Date"] = pd.to_datetime(df["Order_Date"], errors="coerce")
            df["Order_Year"] = df["Order_Date"].dt.year
            df["Order_Month"] = df["Order_Date"].dt.month
            df["Order_Day"] = df["Order_Date"].dt.day
            df = df.drop(columns=["Order_Date"])

        df = df.drop(columns=["Order_ID", "Customer_ID"], errors="ignore")

        numeric_cols = df.select_dtypes(include=["int64","float64"]).columns

        for col in numeric_cols:
            df[col] = df[col].fillna(df[col].mean())
            
        global current_df
        current_df = df    

        numeric_columns = df.select_dtypes(include=["int64", "float64"]).columns.tolist()

        target_column = None

        for col in df.columns:
            if "sales" in col.lower():
                target_column = col
                break

        if target_column is None:
            for col in df.columns:
                if "profit" in col.lower():
                    target_column = col
                    break

        if target_column is None:
            if "sales" in df.columns:
                target_column = "Sales"
            elif "profit" in df.columns:
                target_column = "Profit"
            else:
                target_column = df.select_dtypes(include=["int64","float64"]).columns[-1]

        X = df[numeric_columns].drop(columns=[target_column], errors="ignore")
        X = pd.get_dummies(X, drop_first=True)
        y = df[target_column]

        X = pd.get_dummies(X, drop_first=True)

        X_train, X_test, y_train, y_test = train_test_split(
            X, y, test_size=0.2, random_state=42
        )
        
        print("Target column:", target_column)
        print("Target dtype:", df[target_column].dtype)

        lr_model = LinearRegression()
        lr_model.fit(X_train, y_train)
        lr_predictions = lr_model.predict(X_test)

        lr_mae = mean_absolute_error(y_test, lr_predictions)
        lr_r2 = r2_score(y_test, lr_predictions)

        rf_model = RandomForestRegressor(random_state=42)
        rf_model.fit(X_train, y_train)
        rf_predictions = rf_model.predict(X_test)

        rf_mae = mean_absolute_error(y_test, rf_predictions)
        rf_r2 = r2_score(y_test, rf_predictions)

        dt_model = DecisionTreeRegressor(random_state=42)
        dt_model.fit(X_train, y_train)
        dt_predictions = dt_model.predict(X_test)

        dt_mae = mean_absolute_error(y_test, dt_predictions)
        dt_r2 = r2_score(y_test, dt_predictions)

        best_model = "Linear Regression"
        best_mae = lr_mae
        best_r2 = lr_r2
        final_predictions = lr_predictions

        if rf_r2 > best_r2:
         best_model = "Random Forest"
         best_mae = rf_mae
         best_r2 = rf_r2
         final_predictions = rf_predictions

        if dt_r2 > best_r2:
         best_model = "Decision Tree"
         best_mae = dt_mae
         best_r2 = dt_r2
         final_predictions = dt_predictions

        rows = df.shape[0]
        columns = df.shape[1]

        column_names = df.columns.tolist()
        numeric_columns = df.select_dtypes(include=["int64", "float64"]).columns.tolist()

        total_rows = df.shape[0]
        total_columns = df.shape[1]

        numeric_count = len(df.select_dtypes(include='number').columns)
        text_count = len(df.select_dtypes(include='object').columns)

        missing_values = df.isnull().sum().sum()

        correlation_matrix = df.corr(numeric_only=True)

        target_correlations = correlation_matrix[target_column].drop(target_column)

        top_feature = target_correlations.abs().idxmax()

        ai_insight = f"{target_column} is strongly influenced by {top_feature}."
        feature_names = X.columns.tolist()

        if best_model == "Random Forest":
           importances = rf_model.feature_importances_

        elif best_model == "Decision Tree":
            importances = dt_model.feature_importances_

        elif best_model == "Linear Regression":
            importances = abs(lr_model.coef_)

        else:
            importances = [0]*len(feature_names)

        feature_importance = dict(zip(feature_names, importances))

        sorted_features = sorted(feature_importance.items(), key=lambda x: x[1], reverse=True)

        top_features = [f[0] for f in sorted_features[:3]]

        try:
            correlation_matrix = df.corr(numeric_only=True)
            correlation_data = correlation_matrix.to_dict()
        except:
            correlation_data = {}

        target_distribution = df[target_column].tolist()

        if "Order_Month" in df.columns:

             monthly_sales = df.groupby("Order_Month")[target_column].sum().sort_index().to_dict()

             monthly_orders = df.groupby("Order_Month").size().to_dict()

        else:

            monthly_sales = {}

            monthly_orders = {}
            
        global global_data

        global_data["monthly_sales"] = monthly_sales
        global_data["target_column"] = target_column    

        profit_column = None

        for col in df.columns:

            if "profit" in col.lower():

                profit_column = col

                break

        if profit_column:

            monthly_profit = df.groupby("Order_Month")[profit_column].sum().to_dict()
            monthly_sales_series = df.groupby("Order_Month")[target_column].sum().sort_index()
            cumulative_sales = monthly_sales_series.cumsum().to_dict()

        else:

            monthly_profit = {}

        category_column = None
        for col in df.columns:

            if "category" in col.lower():

                category_column = col

                break

        if category_column:

            sales_by_category = df.groupby(category_column)[target_column].sum().to_dict()

            if profit_column:

                profit_by_category = df.groupby(category_column)[profit_column].sum().to_dict()

            else:

                profit_by_category = {}

        else:

            sales_by_category = {}
            profit_by_category = {}
    
        region_column = "Region"
        sales_column = "Sales"

        df = df.dropna(subset=[region_column, sales_column])

        sales_by_region = df.groupby(region_column)[sales_column].sum().to_dict()
   
            
        sales_column = None

        for col in df.columns:
            if "sale" in col.lower():
                sales_column = col
                break    
            
        print("sales_by_region:", sales_by_region)    
   
            

        segment_column = None
        for col in df.columns:
            if "segment" in col.lower():
                segment_column = col
                break

        if segment_column:
            sales_by_segment = df.groupby(segment_column)[target_column].sum().to_dict()
        else:
            sales_by_segment = {}

        product_column = None
        for col in df.columns:
            if "product" in col.lower():
                product_column = col
                break

        if product_column:

            top_products = (
                df.groupby(product_column)[target_column]
                .sum()
                .sort_values(ascending=False)
                .head(10)
                .to_dict()
            )

        else:
            top_products = {}

        if product_column and profit_column:

            bottom_profit_products = (
                df.groupby(product_column)[profit_column]
                .sum()
                .sort_values()
                .head(10)
                .to_dict()
            )

        else:
            bottom_profit_products = {}

        profit_column = None

        for col in df.columns:
            if any(word in col.lower() for word in ["profit", "earnings", "income"]):
                profit_column = col
                break

        if profit_column and target_column in df.columns:
            sales_profit_scatter = {
                "sales": df[target_column].tolist(),
                "profit": df[profit_column].tolist()
            }
        else:
            print("Profit column not found")
            sales_profit_scatter = {"sales": [], "profit": []}  
      
        discount_column = None

        for col in df.columns:
            if "discount" in col.lower():
                discount_column = col
                break

        if discount_column and profit_column:

            discount_profit_scatter = {
            "discount": df[discount_column].tolist(),
            "profit": df[profit_column].tolist()
            }

        else:

            discount_profit_scatter = {"discount": [], "profit": []}

        sub_category_column = None

        for col in df.columns:
            if "sub" in col.lower() and "category" in col.lower():
             sub_category_column = col
             break

        if sub_category_column:

            sales_by_subcategory = df.groupby(sub_category_column)[target_column].sum().to_dict()

        else:

            sales_by_subcategory = {}


        if profit_column and category_column:

            margin_df = df.groupby(category_column).agg({
                target_column: "sum",
                profit_column: "sum"
            }).reset_index()

            margin_df["margin"] = margin_df[profit_column] / margin_df[target_column]

            profit_margin_category = dict(zip(margin_df[category_column], margin_df["margin"]))

        else:

            profit_margin_category = {}
            
        summary_lines = []
        suggestion_lines = []    

        product_column = None

        for col in df.columns:
            if "product" in col.lower():
                product_column = col
                break

        if product_column:
            product_sales = df.groupby(product_column)[sales_column].sum().to_dict()
        else:
            product_sales = {}


        location_column = None

        for col in df.columns:
            if any(word in col.lower() for word in ["region", "state", "country", "area", "zone"]):
                location_column = col
                break

        if location_column:
            sales_by_location = df.groupby(location_column)[target_column].sum().to_dict()
        else:
            sales_by_location = {}    
            
        monthly_sales1 = df.groupby("Order_Month")[target_column].sum().sort_index().to_dict()
        
        
        if monthly_sales:
            best_month = max(monthly_sales, key=monthly_sales.get)
            summary_lines.append(f"Sales peaked in month {best_month}.")   
        
        if monthly_profit:
            best_profit_month = max(monthly_profit, key=monthly_profit.get)
            summary_lines.append(f"Highest profit was recorded in month {best_profit_month}.")
    
        if sales_by_category:
            top_category = max(sales_by_category, key=sales_by_category.get)
            summary_lines.append(f"{top_category} category generated the highest sales.")

        if sales_by_category:
            low_category = min(sales_by_category, key=sales_by_category.get)
            summary_lines.append(f"{low_category} category has the lowest performance.")
            
        if sales_by_region:
            best_region = max(sales_by_region, key=sales_by_region.get)
            summary_lines.append(f"{best_region} region contributes the most to sales.")    
            
        if top_products:
            top_product = list(top_products.keys())[0]
            
            
        
        
        if profit_margin_category:
            low_margin_cat = min(profit_margin_category, key=profit_margin_category.get)
            suggestion_lines.append(f"Improve profit margins in {low_margin_cat} category.")

        if "discount" in discount_profit_scatter and discount_profit_scatter["discount"]:
            suggestion_lines.append("High discounts may be reducing profitability.")

        suggestion_lines.append("Focus on high-performing products and regions to maximize revenue.")
        best_region = max(sales_by_region, key=sales_by_region.get)
        worst_region = min(sales_by_region, key=sales_by_region.get)

        summary_lines.append(f"{best_region} region generates the highest sales.")
        summary_lines.append(f"{worst_region} region shows comparatively lower sales performance.")
        best_category = max(sales_by_category, key=sales_by_category.get)
        worst_category = min(sales_by_category, key=sales_by_category.get)

        summary_lines.append(f"{best_category} category leads in overall sales.")
        summary_lines.append(f"{worst_category} category is underperforming and may need attention.")
        top_product = max(product_sales, key=product_sales.get)
        low_product = min(product_sales, key=product_sales.get)

        summary_lines.append(f"{top_product} is the top-performing product.")
        summary_lines.append(f"{low_product} has the lowest sales contribution.")
         
        
        summary_text = " ".join(summary_lines)
        suggestion_text = " ".join(suggestion_lines)
            
        return render_template(
            "results.html",
            rows=rows,
            columns=columns,
            column_names=column_names,
            numeric_columns=numeric_columns,
            best_model=best_model,
            mae=round(best_mae, 2),
            r2=round(best_r2, 4),
            lr_r2=round(lr_r2, 4),
            rf_r2=round(rf_r2, 4),
            dt_r2=round(dt_r2, 4),
            total_rows=total_rows,
            total_columns=total_columns,
            numeric_count=numeric_count,
            text_count=text_count,
            missing_values=missing_values,
            ai_insight=ai_insight,
            feature_importance=feature_importance,
            top_features=top_features,
            correlation_data=correlation_data,
            target_distribution=target_distribution,
            monthly_sales=monthly_sales,
            monthly_profit=monthly_profit,
            monthly_orders=monthly_orders,
            sales_by_category=sales_by_category,
            profit_by_category=profit_by_category,
            sales_by_region=sales_by_region,
            
            sales_by_segment=sales_by_segment,
            discount_profit_scatter=discount_profit_scatter,    
            summary_text=summary_text,
            suggestion_text=suggestion_text,
            suggestion_lines=suggestion_lines,
            cumulative_sales=cumulative_sales,

        )
       

        return "No file uploaded"
    
@app.route("/ask", methods=["POST"])
def ask():
    data = request.get_json()
    question = data.get("question", "").lower()

    df = current_df

    response = "I could not understand your question."
    
    region_column = None

    for col in df.columns:
        if col.lower() in ["region", "state", "city", "country"]:
            region_column = col
            break


    product_column = None
    for col in df.columns:
        if "product" in col.lower():
            product_column = col
            break


    date_column = None
    for col in df.columns:
        if "date" in col.lower() or "month" in col.lower():
            date_column = col
            break
  
    target_column = None
    for col in df.columns:
        if "sale" in col.lower():
            target_column = col
            break    

    if "sales" in question and "total" in question:
        col = [c for c in df.columns if "sales" in c.lower()]
        if col:
            response = f"Total sales is {df[col[0]].sum():,.2f}"

    elif "product" in question and ("top" in question or "highest" in question or "best" in question):
        col_p = [c for c in df.columns if "product" in c.lower()]
        col_s = [c for c in df.columns if "sales" in c.lower()]
        if col_p and col_s:
            result = df.groupby(col_p[0])[col_s[0]].sum().idxmax()
            response = f"Top product is {result}"

    elif "sales" in question and ("highest" in question or "max" in question):
        col = [c for c in df.columns if "sales" in c.lower()]
        if col:
            response = f"Highest single sale is {df[col[0]].max():,.2f}"

    elif "profit" in question and "total" in question:
        col = [c for c in df.columns if "profit" in c.lower()]
        if col:
            response = f"Total profit is {df[col[0]].sum():,.2f}"

    elif "profit" in question and "month" in question:
        col_profit = [c for c in df.columns if "profit" in c.lower()]
        col_month = [c for c in df.columns if "month" in c.lower()]
        if col_profit and col_month:
            result = df.groupby(col_month[0])[col_profit[0]].sum().idxmax()
            response = f"Highest profit was in month {result}"

    elif "region" in question and ("best" in question or "highest" in question):
        col_r = [c for c in df.columns if "region" in c.lower()]
        col_s = [c for c in df.columns if "sales" in c.lower()]
        if col_r and col_s:
            result = df.groupby(col_r[0])[col_s[0]].sum().idxmax()
            response = f"Best region is {result}"
            
    elif "month" in question and "sales" in question:
        col_sales = [c for c in df.columns if "sales" in c.lower()]
        col_month = [c for c in df.columns if "month" in c.lower()]
        if col_sales and col_month:
            result = df.groupby(col_month[0])[col_sales[0]].sum().idxmax()
            response = f"Highest sales month is {result}"

    elif "best month" in question:
        col_sales = [c for c in df.columns if "sales" in c.lower()]
        col_month = [c for c in df.columns if "month" in c.lower()]
        if col_sales and col_month:
            result = df.groupby(col_month[0])[col_sales[0]].sum().idxmax()
            response = f"Best month is {result}"        

    elif "discount" in question:
        col = [c for c in df.columns if "discount" in c.lower()]
        if col:
            response = f"Highest discount is {df[col[0]].max():.2f}"

    elif "order" in question:
        response = f"Total number of orders is {len(df)}"
        
    elif "region" in question and ("highest" in question or "top" in question):
        top_region = df.groupby(region_column)[target_column].sum().idxmax()
        answer = f"Top region is {top_region}"  
        
    elif "region" in question and ("lowest" in question or "least" in question):
        low_region = df.groupby(region_column)[target_column].sum().idxmin()
        answer = f"Lowest region is {low_region}"   
        
    elif "product" in question and ("lowest" in question or "least" in question):
        low_product = df.groupby(product_column)[target_column].sum().idxmin()
        answer = f"Lowest performing product is {low_product}"  
        
    elif "month" in question and ("highest" in question or "best" in question):
        best_month = df.groupby(date_column)[target_column].sum().idxmax()
        answer = f"Best month is {best_month}"         

    return jsonify({"answer": response})


from sklearn.linear_model import LinearRegression
import numpy as np

@app.route('/predict')
def predict():

    from sklearn.linear_model import LinearRegression
    import numpy as np
    import matplotlib.pyplot as plt
    import os
    from statsmodels.tsa.statespace.sarimax import SARIMAX
    STATIC_FOLDER = 'static'

    global df

    if df is None:
        return "No dataset uploaded"
    df.columns = df.columns.str.strip()

    df['Sales'] = pd.to_numeric(df['Sales'], errors='coerce')
    df = df.dropna(subset=['Sales'])

    target_column = None
    product_column = None

    for col in df.columns:
        if "sale" in col.lower():
            target_column = col
        if "product" in col.lower():
            product_column = col

    X = np.arange(len(df)).reshape(-1, 1)
    y = df[target_column].values

    model = LinearRegression()
    model.fit(X, y)

    future_X = np.arange(len(df), len(df) + 6).reshape(-1, 1)
    predictions = model.predict(future_X)

    max_value = max(predictions)
    min_value = min(predictions)

    best_month = list(predictions).index(max_value) + 1
    lowest_month = list(predictions).index(min_value) + 1

# product analysis (based on past)
    best_product = None
    lowest_product = None

    if product_column:
        grouped = df.groupby(product_column)[target_column].sum()
        best_product = grouped.idxmax()
        lowest_product = grouped.idxmin()
    
    summary = f"""
<p>
The forecast for the upcoming six months indicates that sales performance is expected to vary across the period. 
The highest projected sales are expected in month {best_month}, reaching approximately {max_value:.2f}, 
while the lowest sales may occur in month {lowest_month} with values around {min_value:.2f}. 
This variation suggests fluctuating demand patterns in the near future.
</p>

<p>
From a product perspective, {best_product} is expected to remain the strongest contributor to overall revenue, 
while {lowest_product} may continue to underperform. This indicates that customer preference is strongly aligned 
towards certain products, and others may require improvement in quality, pricing, or marketing.
</p>

<p>
The predicted trend suggests that the business should focus more on high-performing products and strategically 
plan inventory and promotions during stronger months. At the same time, weaker months should be supported with 
marketing campaigns or discounts to maintain stable revenue.
</p>

<p>
To improve overall performance, the company may consider optimizing production for high-demand products, 
reducing inefficiencies in low-performing segments, and adopting targeted marketing strategies. 
These actions can help stabilize sales and drive better growth in the predicted period.
</p>
"""
    date_column = "Order Date"
    sales_column = "Sales"
    # CREATE DATE COLUMN
    df.columns = df.columns.str.strip()

    df['Order Date'] = pd.to_datetime(
        df['Order_Year'].astype(str) + '-' +
        df['Order_Month'].astype(str) + '-' +
        df['Order_Day'].astype(str)
    )

# ---------- 1. TOTAL SALES FORECAST ----------
    df_monthly = df.resample('ME', on='Order Date')['Sales'].sum()
    
    model = SARIMAX(
    df_monthly,
    order=(1,1,1),
    seasonal_order=(1,1,1,12)
    )
    results = model.fit(disp=False)

    forecast = results.forecast(steps=6)

    predicted_sales = list(forecast)
    months = [f"Month {i+1}" for i in range(6)]

# ---------- 2. REGION FORECAST ----------
    region_forecast = {}
    regions = df['Region'].unique()
    for region in regions:
        df_region = df[df['Region'] == region]

        df_region_monthly = df_region.resample('ME', on=date_column)[sales_column].sum()

        df_region_monthly = df_region_monthly.dropna()

        if df_region_monthly.empty or len(df_region_monthly) < 3:
            continue

        model = SARIMAX(
        df_region_monthly,
        order=(1,1,1),
        seasonal_order=(1,1,1,12)
        )
        results = model.fit(disp=False)

        forecast = results.forecast(steps=6)

        region_forecast[region] = float(sum(forecast))

# ---------- 3. PRODUCT FORECAST ----------
    product_forecast = {}

    top_products = df.groupby('Product_Name')['Sales'].sum()\
                     .sort_values(ascending=False).head(5)

    for product in top_products.index:
        try:
            df_product = df[df['Product_Name'] == product]

            df_product_monthly = df_product.resample('ME', on='Order Date').sum()

            df_product_monthly = df_product_monthly.dropna()

            sales_series = df_product_monthly['Sales']

       
            if sales_series.empty or len(sales_series) < 4:
                continue

            if sales_series.nunique() <= 1:
                continue

            model = SARIMAX(sales_series,
                            order=(1,1,1),
                            seasonal_order=(1,1,1,12))

            results = model.fit(disp=False)

            forecast = results.forecast(steps=6)

            product_forecast[product] = float(sum(forecast))

        except Exception as e:
            print(f"Skipping product {product} due to error:", e)
            continue



    import numpy as np

    summary_points = []

    if predictions[-1] > predictions[0]:
        summary_points.append({
            "title": "Overall sales may increase over the next 6 months.",
            "reason": "Predicted values show a steady upward trend indicating possible growth in demand."
        })
    else:
        summary_points.append({
            "title": "Overall sales may decline in the coming months.",
            "reason": "Predicted values are decreasing, suggesting a possible drop in demand."
        })

    peak_index = int(np.argmax(predictions))
    summary_points.append({
        "title": f"Sales might peak around Month {peak_index+1}.",
        "reason": "This month has the highest predicted sales value among all forecasted months."
    })

    low_index = int(np.argmin(predictions))
    summary_points.append({
        "title": f"Sales may be lowest around Month {low_index+1}.",
        "reason": "This month has the lowest predicted value, indicating weaker performance."
    })

    avg_sales = np.mean(predictions)
    summary_points.append({
        "title": f"Average monthly sales might be around {avg_sales:.2f}.",
        "reason": "This value represents the mean of all predicted sales values."
    })

    growth = predictions[-1] - predictions[0]
    summary_points.append({
        "title": f"There might be a change of approximately {growth:.2f} in sales over the forecast period.",
        "reason": "This is calculated as the difference between the first and last predicted values."
    })

    product_column = None
    for col in df.columns:
        if "product" in col.lower():
            product_column = col
            break

    if product_column:
        product_data = df.groupby(product_column)['Sales'].sum().sort_values(ascending=False)

        top_product = product_data.index[0]
        low_product = product_data.index[-1]

        summary_points.append({
            "title": f"{top_product} might continue to perform well.",
            "reason": "It has the highest historical sales, suggesting strong customer demand."
        })

        summary_points.append({
            "title": f"{low_product} may show lower performance.",
            "reason": "It has comparatively lower sales and may require improvement strategies."
        })

    region_column = None
    for col in df.columns:
        if "region" in col.lower() or "state" in col.lower() or "location" in col.lower():
            region_column = col
            break

    if region_column:
        region_data = df.groupby(region_column)['Sales'].sum().sort_values(ascending=False)

        top_region = region_data.index[0]
        low_region = region_data.index[-1]

        summary_points.append({
            "title": f"{top_region} region might generate higher revenue.",
            "reason": "This region has historically shown stronger sales performance."
        })

        summary_points.append({
            "title": f"{low_region} region may require attention.",
            "reason": "Lower sales in this region indicate possible weak market performance."
        })

    summary_points.append({
        "title": "Focusing on high-performing products may improve overall revenue.",
        "reason": "Investing in strong-performing items can maximize returns."
    })

    summary_points.append({
        "title": "Improving low-performing areas might balance sales performance.",
        "reason": "Enhancing weaker segments can stabilize overall business growth."
    })  
    
    return render_template(
    "predict.html",
    summary=summary,
     months=months,
    predicted_sales=predicted_sales,
    region_forecast=region_forecast,
    product_forecast=product_forecast,
    
    summary_points=summary_points,
   
)

   

if __name__ == "__main__":
    app.run(debug=True)
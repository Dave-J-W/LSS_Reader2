"""Joining reflectivity scans: the "legacy" chain.

``join`` is the reader's ``oneDjoin`` moved here unchanged (only ``self``
removed), so that scripts and the window share one implementation.
Behaviour that is known to be questionable is kept on purpose, because
the legacy output must stay byte-identical (handoff/19, section 2.5):

* the new scan is interpolated with a cubic spline in linear intensity
  (PHYSICS_ISSUES P1), where it has the 4 points a cubic needs; a scan of
  2 or 3 points is interpolated linearly (``spline``, #461: scipy raised
  there, and the whole reflectivity set was lost);
* the scale factor's error is folded into the points (P4);
* with ``mtype='merge'`` the scaled values are written back into
  ``data2`` in place (hand-off trap T3) — pass a copy if that matters.

``mtype='fac'`` returns (factor, xmin, xmax, ymin, ymax) for previewing an
overlap; ``mtype='merge'`` returns the joined (N, 3) array. ``factor``
(merge only): (factor, error) to use instead of fitting it, e.g. the known
absorber ratio (lss_core.absorbers.Foils.step); everything else is as with
the fitted factor. ``fitted_factor`` gives (factor, error) as merge fits it,
without joining.
"""
import numpy as np
from scipy.interpolate import interp1d
from scipy.optimize import curve_fit


def polynomial(x, *p):
    return sum([p[i] * x ** i for i in range(len(p))])


def fresnel(q, qc):
    """Fresnel reflectivity without absorption; 1 for q < qc."""
    fre = []
    for qx in q:
        if qx < qc:
            fre.append(1)
        else:
            fre.append(((qx - np.sqrt(qx ** 2 - qc ** 2)) / (qx + np.sqrt(qx ** 2 - qc ** 2))) ** 2)
    return np.array(fre)


def _three_columns(data):
    if len(data[0])>3:   #keep only first three columns
        for i in range(len(data[0])-3):
            data=np.delete(data,-1,1)
    return data


SPLINE_POINTS = 4      # a cubic interp1d needs 4 points


def spline(x, y):
    """The new scan's interpolant at a join: ``interp1d(kind='cubic')``, as
    the legacy chain always used, where the scan has ``SPLINE_POINTS``
    points; linear on 2 or 3 points (as ``patching.interp_factor``); on one
    point, its own value at its own Q_z. On fewer than 4 points scipy's cubic
    raised (#461: a short last scan lost its whole reflectivity set). Every
    scan of 4 points or more gives the same numbers as before."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) >= SPLINE_POINTS:
        return interp1d(x, y, kind='cubic')
    if len(x) >= 2:
        return interp1d(x, y, kind='linear')

    def own(q):
        q = np.asarray(q, float)
        off = np.atleast_1d(q)[np.atleast_1d(q) != x[0]]
        if off.size:
            raise ValueError('a one-point scan (Qz %g) has no value at Qz %s'
                             % (x[0], ', '.join('%g' % v for v in off[:3])))
        return np.full(q.shape, y[0])
    return own


def _fit_factor(data1x, data1y, data1yerr, data2x, data2y, data2yerr, overlap1):
    f=spline(data2x,data2y)
    ferr=spline(data2x,data2yerr)
    x=data1x[overlap1]
    with np.errstate(divide='ignore', invalid='ignore'):
        y=data1y[overlap1]/f(x)
        yerr=y*np.sqrt(((data1yerr[overlap1]/data1y[overlap1])**2+(ferr(x)/f(x))**2))
    # #674: a point whose ratio or error is not a finite number (a zero on either scan: frames with no
    # reflection where the geometry puts it) made curve_fit raise "array must not contain infs or NaNs".
    # Such points are left out; where none is left, the join is refused with the reason. A join whose
    # points are all finite is fitted exactly as before.
    # (yerr carries y's sign; a negative net point was fitted before and still is.)
    ok=np.isfinite(y)&np.isfinite(yerr)&(yerr!=0)
    if not len(x):
        raise ValueError('the join has no point in the overlap of the two scans')
    if not ok.any():
        raise ValueError('the join at Qz %.4g to %.4g has no point with a non-zero value on both scans '
                         '(no reflection found in the frames there?)' % (np.min(x), np.max(x)))
    x,y,yerr=x[ok],y[ok],yerr[ok]
    if len(x)==1:
        # one point in the overlap (e.g. the new scan's first point dropped): no scatter to
        # scale by, so curve_fit's covariance was infinite and every later point got an
        # infinite or NaN error; the ratio's own counting error instead (2026-11-24)
        return float(y[0]), float(yerr[0])
    pfit,pcov=curve_fit(polynomial,x,y,p0=[1],sigma=yerr) #fit the data with the scale factor
    return pfit[0], pcov[0][0]**0.5


def fitted_factor(data1, data2):
    """(factor, error) that join(mtype='merge') would fit; changes nothing."""
    data1, data2 = _three_columns(np.array(data1, dtype=float)), _three_columns(np.array(data2, dtype=float))
    overlap1=np.where(data1[:,0]>=data2[0,0])
    return _fit_factor(data1[:,0], data1[:,1], data1[:,2], data2[:,0], data2[:,1], data2[:,2], overlap1)


def join(data1, data2, mtype='fac', factor=None):
    """Join two reflectivity curves (columns Qz, R, sigma); see module docstring."""
    if len(data1[0])>3:   #keep only first three columns
        for i in range(len(data1[0])-3):
            data1=np.delete(data1,-1,1)
    if len(data2[0])>3:   #keep only first three columns
        for i in range(len(data2[0])-3):
            data2=np.delete(data2,-1,1)
    data1x=data1[:,0] #get qz from data1
    data1y=data1[:,1] #get ref from data1
    data2x=data2[:,0] #get qz from data2
    data2y=data2[:,1] #get ref from data2
    
   # print data1
   # print data2
    overlap2=np.where(data2x<=data1x[-1]) #create an array for where data2 having smaller qz than points in data1
    #overlap1=np.where(np.logical_and(data1x>=data2x[0],data1x<=data2x[overlap2[0][-1]])) #create an array for where data1 having larger qz than the first point in data2 and smaller qz than the last point in data2[overlap2]
    overlap1=np.where(data1x>=data2x[0])  
   # print data1x[overlap1], data2x[overlap2]
    #f=interp1d(data2x[overlap2],data2y[overlap2], kind='linear')
    f=spline(data2x,data2y)
    if mtype=='fac':
        fac=np.sum(data1y[overlap1])/np.sum(f(data1x[overlap1]))
       # print min(np.min(data1y[overlap1]),np.min(data2y[overlap2]*fac))
        if overlap1[0][0]==0:
            overlap1[0][0]=1
        if overlap2[0][-1]==len(data2x)-1:
            overlap2[0][-1]=len(data2x)-2
        return fac, data1x[overlap1[0][0]-1],data2x[overlap2[0][-1]+1],min(np.min(data1y[overlap1[0][0]-1:]),np.min(data2y[:overlap2[0][-1]+2]*fac)),max(np.max(data1y[overlap1[0][0]-1:]),np.max(data2y[:overlap2[0][-1]+2]*fac))
        
    elif mtype=='merge':
        data1yerr=data1[:,2] #get error from data1
        data2yerr=data2[:,2] #get error from data2
        if factor is None:
            fac,facerr=_fit_factor(data1x,data1y,data1yerr,data2x,data2y,data2yerr,overlap1)
        else:
            fac,facerr=float(factor[0]),float(factor[1])
        data2y=data2y*fac           #scale data2 with the fac and facerr
        data2yerr=np.sqrt(data2yerr**2*fac**2+data2y**2*facerr**2/fac**2)
        data2[:,1]=data2y  #this also changed the data self.scanqzframe[self.pilrefsort[self.pilreforder+1]]
        data2[:,2]=data2yerr
        data=data1[:overlap1[0][0],:] #get the first part of merged data from data1
        #f2=interp1d(data2x[overlap2],data2y[overlap2], kind='linear')
        #f2err=interp1d(data2x[overlap2],data2yerr[overlap2], kind='linear')
        f2=spline(data2x,data2y)
        f2err=spline(data2x,data2yerr)
        data3y=f2(data1x[overlap1])   #interpolate the data2 after the scaling
        data3yerr=f2err(data1x[overlap1])
        for i in range(overlap1[0][0],overlap1[0][-1]+1): #get the second part of merged data from data2
            data=np.vstack((data,(data1x[i], (data1y[i]+data3y[i-overlap1[0][0]])/2.0,np.sqrt(data1yerr[i]**2+data3yerr[i-overlap1[0][0]]**2)/2.0)))
        if data1x[-1]>=data2x[-1]:  #part 3 patching
            datalast=data1[overlap1[0][-1]+1:,:]
        else:
            datalast=data2[overlap2[0][-1]+1:,:]
        data=np.vstack((data,datalast))
    
        return data

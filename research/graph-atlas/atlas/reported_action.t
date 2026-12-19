use strict;
use warnings;
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use ReportedAction qw(messages coverage);
sub match {
    my ($name,$desc)=@_;
    return coverage($name,messages($desc));
}
my $line="Caused by: a.b.ValueException: Can't store escaped path";
is(match('escapePath',$line),1,'past tense');
is(match('storePath',$line),2,'literal');
is(match('getPath',$line),0,'one term');
is(match('storePathValue',$line),0,'partial');
is(match('storePath',"a.b.BadError: store pair\na.b.BadError: invalid path"),0,'no mixing');
is(match('storePath',"I think store path was wrong."),0,'no prose');
is(match('storePath',"x.StorePathException: invalid path"),0,'ignore type');
is(match('storePath',"x.BadError: check path at org.k.Store.storePath(X.java:5)"),0,'ignore frames');
is(match('storePath',"x.BadError: issue in org.k.StorePath"),0,'ignore qualified symbols');
is(match('storePath',"x.BadError: visit https://example.org/store/path"),0,'ignore URL');
is(match('formatXMLFile',"x.BadError: formatting XML files"),1,'acronym and plural');
is(match('readEntry',"java.lang.IllegalArgumentException: read all entries"),1,'plural y');
is(match('storePath',"$line\nx.BadError: storing paths"),2,'best single line');
done_testing();

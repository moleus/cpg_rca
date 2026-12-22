use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows);

my $path='results/crossings62.csv';
my $out=qx{$^X atlas/crossings62.pl};
is($?,0,'replay');
open my $f,'<',$path or die $!;
is($out,do {local $/; <$f>},'complete replay');
my @rows=rows($path);
is(scalar @rows,249,'mismatches');
my (%ids,%helper,%issues,%alternates,%only,%pairs,%sites);
my ($names,$direct,$bad)=(0,0,0);
for my $e (@rows) {
    my $k=join '/',@$e{qw(issue method_id)};
    ++$ids{$k};
    $bad++ if $e->{entry}==$e->{exit} || $e->{arg_owner}==$e->{exit_owner};
    $direct+=$e->{parameter_return};
    if ($e->{name} ne 'checkNotNull') { $only{$k}=0; next }
    ++$names;
    $only{$k}//=1;
    $bad++ unless $e->{parameter_return} && $e->{issue}=~/^FLINK-/
        && $e->{result_file} eq 'flink-core/src/main/java/org/apache/flink/util/Preconditions.java';
    $helper{$k}=1;
    $issues{$e->{issue}}=1;
    $sites{join('/',@$e{qw(issue exit)})}=1;
    $pairs{join('/',@$e{qw(issue entry exit)})}=1;
    my $kind=$e->{alternate24}>0?'near':$e->{alternate}>0?'far':'missing';
    $alternates{$kind}{$k}=1;
}
is($bad,0,'validated sites and resolved declaration');
is($names,199,'helper crossings');
is($direct,206,'direct parameter reads');
is(scalar keys %ids,215,'conflicting witnesses');
is(scalar keys %helper,191,'helper witnesses');
is(scalar keys %issues,55,'reports');
is(scalar keys %sites,65,'distinct exit sites by snapshot');
is(scalar keys %pairs,132,'pairs by snapshot');
is(scalar(grep {$_} values %only),171,'only this helper');
is_deeply([map {scalar keys %{$alternates{$_}}} qw(near far missing)],[61,58,72],'alternative routes');
done_testing;

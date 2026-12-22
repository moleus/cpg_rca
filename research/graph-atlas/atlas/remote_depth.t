use strict;
use warnings FATAL => 'all';
use Test::More;
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(sum);
my @all=rows('results/remote-depth.csv');
is(scalar @all,25,'full denominator');
is_deeply([map {$_->{issue}} grep {$_->{added} || $_->{call_before}!=$_->{call_after} ||
    $_->{receiver_before}!=$_->{receiver_after}} @all],['TUSCANY-1939'],'one change');
my ($t)=grep {$_->{issue} eq 'TUSCANY-1939'} @all;
is_deeply([@$t{qw(added call_before call_after receiver_before receiver_after)}],[18,7,2,0,1],'recovered observations');
sub hit {return $_[0]>0 && $_[0]<=10}
sub verify {
    my ($side,$outside,$expected)=@_;
    my @g=grep {my $v=$_->{"call_$side"}; ($v<0 || $v>2) && (!$outside || $_->{outside})} @all;
    my @hits=map {my $f=$_; scalar grep {hit($_->{$f})} @g} qw(initialized hard rank);
    my @kept=map {my $f=$_; scalar grep {$_->{$f}} @g} ('retrieved','hard_targets',"receiver_$side");
    my @caps=map {my $f=$_; scalar grep {hit($_->{rank}) || $_->{$f}>0} @g} ("receiver_$side","call_$side");
    my @edits=map {my $f=$_; sum map {$_->{$f}} @g} qw(gold retrieved hard_targets);
    is_deeply([scalar @g,@edits,@hits,@kept,@caps],$expected,"$side outside=$outside");
}
verify('before',0,[14,27,18,6,3,1,4,11,5,7,8,13]);
verify('before',1,[13,25,16,5,2,0,3,10,4,6,7,12]);
verify('after',0,[13,22,16,6,3,1,4,10,5,7,8,12]);
verify('after',1,[12,20,14,5,2,0,3,9,4,6,7,11]);
my $returns=index_by('whole/results/pm-returns/cases.csv','issue');
my $labels=index_by('whole/results/pm-returns/edits.csv',qw(issue id));
is(scalar keys %$labels,55,'return check edit count');
is_deeply([sort keys %$returns],[sort map {$_->{issue}} @all],'return audit covers the full panel');
for my $r (@all) {
    my $c=$returns->{$r->{issue}};
    my @edits=grep {$_->{issue} eq $r->{issue}} values %$labels;
    my $count=grep {$_->{original}>0} @edits;
    die $r->{issue} unless $r->{wave} eq $c->{wave} && $r->{gold}==$c->{edits} &&
        @edits==$r->{gold} && $r->{receiver_before}==$count && $c->{original_deep}==($count>0) &&
        $c->{deep}<=$c->{original_deep} && $c->{valid24}<=$c->{saved};
    for my $field (qw(deep valid24 saved first_valid)) {
        die "$r->{issue} $field" unless $c->{$field}==(scalar(grep {$_->{$field}} @edits)>0);
    }
}
for my $part (0,1,2) {
    my @g=grep {!$part || $_->{far_before} && ($part==1 || $_->{outside})} @all;
    my @cap=map {my $f=$_; scalar grep {$returns->{$_->{issue}}{deep} || hit($_->{$f})} @g} qw(initialized rank);
    my @reached=map {my $f=$_; scalar grep {$returns->{$_->{issue}}{$f}} @g} qw(valid24 deep);
    is_deeply([scalar @g,@reached,@cap],([25,12,13,16,15],[14,5,6,8,7],[13,4,5,7,6])[$part],"valid returns $part");
}
done_testing();

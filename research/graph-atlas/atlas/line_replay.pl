use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use List::Util qw(min any);
chdir "$FindBin::Bin/.." or die $!;
my $dir='whole/results/line-transfer';
my $inventory=index_by('results/line-ceiling-cases.csv','issue');
my $case=index_by("$dir/cases.csv",qw(issue model view));
my $receipts=index_by("$dir/receipts.csv",qw(issue model arm));
my $random=index_by("$dir/random.csv",qw(issue model));
my $base=index_by('whole/results/seventeenth/sensitivity/edits.csv',qw(issue id));
my $local=index_by('results/seventeenth-lines.csv',qw(issue id));
my $roles=index_by('results/seventeenth-roles.csv',qw(issue id));
my $previous=index_by('results/seventeenth-reviewed.csv',qw(issue view));
my @routes=qw(values receiver deep_values deep_receiver wide log exact raw_exact raw_methods prod_walk);
my @all=qw(base line_two line_only);
my @dev=(@all,qw(shared shared_union));
my (%edits,%seen);
for my $e (rows("$dir/edits.csv")) {
    my ($q,$id,$m)=@$e{qw(issue id model)};
    my $k="$q/$id";
    die "$k duplicate or invalid" if $seen{"$k/$m"}++ || !$inventory->{$q} || $id<1 || $id>$e->{pool};
    my @views=('any');
    if ($inventory->{$q}{overlap} eq 'development') {
        my $b=$base->{$k};
        die "$k label" unless $b && $b->{role} eq $roles->{$k}{role} && $e->{role} eq $b->{role}
            && $b->{registered}==$b->{union} && $e->{base}==$b->{$m};
        if ($m eq 'initialized') {
            my $r=$local->{$k};
            die "$k initialized" unless $e->{base}==$r->{prior} && $e->{line_two}==$r->{line_two}
                && $e->{line_only}==$r->{line_only};
        }
        push @views,'substantive' unless $e->{role}=~/^(format|unrelated)$/;
        push @views,'remote' if $e->{role} eq 'behavior';
    }
    for my $s ($inventory->{$q}{overlap} eq 'development' ? @dev : @all) {
        die "$k $s" unless $e->{$s}>=1 && $e->{$s}<=$e->{pool};
    }
    push @{$edits{"$q/$m/$_"}},$e for @views;
}
my %summary;
sub hit { return $_[0]>0 && $_[0]<=10 ? 1:0 }
for my $q (sort keys %$inventory) {
    my $r=$inventory->{$q};
    my $dev=$r->{overlap} eq 'development';
    my @scores=$dev ? @dev : @all;
    for my $m (qw(initialized registered)) {
        my $k="$q/$m";
        my ($b,$t,$i)=map {$receipts->{"$k/$_"}} qw(base line_two line_only);
        for my $a ($b,$t,$i) {
            die "$k receipt" unless $a && $a->{status} eq 'ok' && $a->{scores}=~/^[a-f0-9]{64}$/
                && $a->{wave} eq $r->{wave} && ($a->{promoted} || $a->{scores} eq $b->{scores});
        }
        my $any=$case->{"$k/all"};
        die "$k pool" unless $any->{keys}==$r->{gold} && $any->{repo} eq $r->{repo} && $any->{wave} eq $r->{wave};
        die "$k original" if $m eq 'initialized' && $any->{base}!=$r->{initialized};
        if (!$dev) {
            my $a=$random->{$k};
            die "$k historical" unless $a && !$i->{promoted} && $a->{two}==$t->{promoted}
                && $a->{before}==$any->{base} && $a->{after}==$any->{line_two}
                && $a->{candidates}==$any->{pool} && $a->{overlap}==($r->{overlap} eq 'shared' ? 1:0);
        }
        for my $v ($dev ? qw(any substantive remote):'any') {
            my $ee=$edits{"$k/$v"} // [];
            my %rank;
            for my $s (@scores) {
                $rank{$s}=@$ee ? min(map {$_->{$s}} @$ee) : 0;
            }
            if ($v ne 'substantive') {
                my $c=$v eq 'any' ? $any : $case->{"$k/behavior"};
                die "$k $v ranks" unless $c->{keys}==@$ee && !grep {$rank{$_}!=$c->{$_}} @scores;
            }
            if ($dev && $m eq 'initialized') {
                my $p=$previous->{"$q/$v"};
                die "$k $v reference" unless $p->{labels}==@$ee &&
                    join('/',@$p{qw(prior line_two line_only)}) eq (@$ee ? join('/',@rank{@all}):'//');
            }
            my @groups=($r->{overlap});
            push @groups,'historical' unless $dev;
            for my $g (@groups) {
                my $out=$summary{"$g,$m,$v"} //= {};
                ++$out->{reports};
                $out->{labels}+=@$ee;
                $out->{with_label}+=(@$ee ? 1:0);
                for my $s (@scores) { $out->{$s}+=hit($rank{$s}) }
                next if $dev;
                my $h=hit($rank{base});
                $out->{small}+=hit($t->{promoted}<10 ? $rank{line_two}:$rank{base});
                $out->{tier_oracle}+=($h || $random->{$k}{selected_targets} ? 1:0);
                my $data=$h || any {$r->{$_.'_targets'}>0} @routes;
                my $directed=$data || $r->{calls_targets} || $r->{backcall_targets};
                my $mixed=$directed || $r->{deep_bothcall_targets};
                $out->{data}+=($data?1:0);
                $out->{directed}+=($directed?1:0);
                $out->{mixed}+=($mixed?1:0);
                die "$q control" if $m eq 'initialized' && ( !!$data!=!!$r->{prior_data}
                    || !!$directed!=!!$r->{prior_directed} || !!$mixed!=!!$r->{prior_mixed});
            }
        }
    }
}
my @columns=(qw(reports labels with_label),@dev,qw(small tier_oracle data directed mixed));
print join(',',qw(group model view),@columns),"\n";
for my $k (sort keys %summary) {
    print join(',',$k,map {$summary{$k}{$_}//''} @columns),"\n";
}

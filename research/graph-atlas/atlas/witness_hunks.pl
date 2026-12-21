use strict;
use warnings FATAL => 'all';
use FindBin;
use lib $FindBin::Bin;
use AtlasTables qw(rows index_by);
use Digest::SHA;
use Time::HiRes qw(usleep);

sub boundaries {
    my ($h,$line,$low,$high) = @_;
    my ($old,$beside) = (0,0);
    for my $range (@$h) {
        my ($a,$n) = @$range;
        if ($n) {
            $old=1 if $line >= $a && $line < $a+$n;
        } elsif ($low <= $a && $a < $high) {
            $beside=1 if $line == $a || $line == $a+1;
        }
    }
    return ($old,$beside);
}

sub read_hunks {
    my ($file,$sha) = @_;
    open my $h,'<:raw',$file or die "$file $!";
    my $hash = Digest::SHA->new(256);
    my ($path,%ranges,$remain);
    while (my $line=<$h>) {
        $hash->add($line);
        if ($line =~ /^diff --git /) {
            die "$file old range" if $remain;
            undef $path;
        } elsif ($line =~ /^@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@/) {
            die "$file hunk" if $remain;
            $remain = $2 // 1;
            push @{$ranges{$path}},[0+$1,0+$remain] if defined $path;
        } elsif ($remain) {
            die "$file expected zero context" if $line =~ /^ /;
            $remain-- if $line =~ /^-/;
        } elsif ($line =~ m{^--- a/(.+\.java)$}) {
            $path=$1;
        }
    }
    close $h or die $!;
    die "$file integrity" unless !$remain && $hash->hexdigest eq $sha;
    return \%ranges;
}

sub evidence {
    my ($p,$points,$ranges) = @_;
    my ($path,$low,$high) = $p->{method} =~ /^(.+\.java):(\d+)-(\d+) /;
    die $p->{method} unless $path;
    my ($old,$adjacent,$first,$same,$wrong,$unknown) = (0)x6;
    my @pending;
    for my $i (reverse 0..$#$points) {
        my $v=$points->[$i];
        die 'step' unless $v->{step}==$i;
        my $edge=$v->{edge};
        @pending=() if $edge eq 'store' || $edge eq 'load';
        if ($edge eq 'return') {
            push @pending,$points->[$i+1]{id};
        } elsif ($edge eq 'argument' && @pending) {
            my $site=pop @pending;
            if ($v->{parallels}!=1 || !$v->{argument_site}) { $unknown++ }
            elsif ($v->{argument_site}==$site) { $same++ }
            else { $wrong++ }
        }
        next if !$ranges || $v->{owner}!=$p->{method_id} || $v->{file} ne $path;
        my $line=$v->{line};
        next unless $low<=$line && $line<=$high;
        my ($a,$b)=boundaries($ranges->{$path}//[],$line,$low,$high);
        $old ||= $a;
        $first=$a if !$i;
        $adjacent ||= $b;
    }
    return ($first,$old,$adjacent,$same,$wrong,$unknown);
}

sub callee_check {
    my ($map,$frame,$key,$end)=@_;
    return (0,0) unless $frame && $map->{$key} && $end->{op} eq 'call' && length $end->{name};
    return $map->{$key}{$end->{name}} ? (1,0) : (0,1);
}

sub main {
    my ($cache,$dest,$pilot)=@_;
    die 'expected diff cache and output path' unless $dest && (!$pilot || $pilot =~ /^--(?:pilot|strict)$/);
    my $root='whole/results/original-witness';
    my $checks=$pilot && $pilot eq '--pilot' ? {} :
        index_by("$root/checks.csv.gz",qw(issue method_id mode rule));
    my $strict=$pilot && $pilot eq '--strict';
    my %include=map { $_->{issue}=>1 } grep { $_->{strict} } rows("$root/cases.csv");
    die 'strict census' if $strict && keys(%include)!=60;
    my $labels=index_by('whole/results/full-roots/targets.csv',qw(issue method));
    my $roots=index_by("$root/roots.csv.gz",qw(issue method_id));
    my %lines;
    my %next;
    for my $pair (rows('results/caller-lines.tsv')) {
        $next{join('/',@$pair{qw(issue stem method line)})}{$pair->{callee}}=1;
    }
    for my $frame (rows('results/stack-original.tsv')) {
        $lines{join('/',@$frame{qw(issue stem method line)})}=1;
    }
    my %review=map { $_->{issue}=>$_->{mechanism} } map { rows("$_-reviews.csv") } qw(flink zookeeper original);
    my %hash=map { $_->{issue}=>$_->{patch_sha256} } rows('results/changes-dev.csv');
    my (%diffs,%points,%seen,%total,%counts);
    open my $h,'-|','gzip','-dc',"$root/steps.csv.gz" or die $!;
    chomp(my $line=<$h>);
    my @cols=split /,/,$line;
    die 'unknown step schema' unless $cols[3] eq 'rule';
    while (<$h>) {
        usleep(30000) if $.%1500==0;
        next unless /^[^,]+,\d+,[^,]+,(?:shortest|static_simple|instance_simple),/;
        chomp;
        my @row=split /,/,$_,-1;
        die "step width $." unless @row==@cols;
        my %r;
        @r{@cols}=@row;
        next if $strict && !$include{$r{issue}};
        my $key=join('/',@r{qw(issue method_id mode rule)});
        push @{$points{$key}},\%r;
    }
    close $h or die $!;
    open my $out,'>',$dest or die $!;
    my @fields=qw(first_old any_old beside_insert same cross ambiguous log_sink frame_line callee_match callee_other);
    print $out join(',',qw(issue method_id mode rule status assessed steps),@fields),"\n";
    for my $p (rows("$root/paths.csv.gz")) {
        my ($q,$id,$mode,$status)=@$p{qw(issue method_id mode status)};
        next if $strict && !$p->{strict};
        die 'unknown review' unless $review{$q};
        my $checked=$review{$q} ne 'unassessed';
        $diffs{$q}//=read_hunks("$cache/$q.diff",$hash{$q}) if $checked;
        my $ref=$labels->{"$q/$p->{method}"};
        die "$q label" unless $ref && $ref->{$mode}==$p->{distance} && $ref->{off_root}==($status ne 'direct_root');
        my @groups=$strict ? () : ('intake');
        push @groups,'strict' if $p->{strict};
        push @groups,'trace_free' if $p->{trace_free};
        for my $rule (qw(shortest static_simple instance_simple)) {
            my $key=join('/',$q,$id,$mode,$rule);
            die "duplicate $key" if $seen{$key}++;
            my $d=$rule eq 'shortest' ? $p->{distance} : $p->{$rule};
            my $nodes=delete($points{$key})//[];
            die "length $key" unless @$nodes==$d+1;
            my @e=evidence($p,$nodes,$diffs{$q});
            my ($log,$frame,@callee)=(0,0,0,0);
            if (@$nodes) {
                my $end=$nodes->[-1];
                my $r=$roots->{"$q/$end->{owner}"} or die "missing endpoint $key";
                my ($file,$name)=$r->{method}=~/^(.+\.java):\d+-\d+ (.+)$/;
                die "endpoint $key" unless $file && $file eq $end->{file};
                my ($stem)=$file=~m{(?:^|/)([^/]+)\.java$};
                $log=($end->{root}&1)?1:0;
                $frame=($end->{root}&2) && $lines{"$q/$stem/$name/$end->{line}"} ? 1:0;
                @callee=callee_check(\%next,$frame,"$q/$stem/$name/$end->{line}",$end);
            }
            push @e,$log,$frame,@callee;
            unless ($pilot && $pilot eq '--pilot') {
                my $check=$checks->{$key} or die "missing $key";
                die "inconsistent $key" unless $d==$check->{steps} && join('/',@e[3..5]) eq
                    join('/',@$check{qw(same_site different_site ambiguous_site)});
            }
            if ($rule eq 'shortest') {
                die "pairs $key" unless join('/',@e[3..5]) eq join('/',@$p{qw(same_site different_site ambiguous_site)});
            }
            print $out join(',',$q,$id,$mode,$rule,$status,0+$checked,$d,@e),"\n";
            for my $g (@groups) {
                my $name=join(',',$g,$mode,$rule);
                $total{$name}{$q}=1;
                next unless $status eq 'reached' && $d>0;
                my $r=($counts{$name}//={});
                $r->{reached}{$q}=1;
                next unless $checked;
                $r->{assessed}{$q}=1;
                for my $j (0..$#fields) { $r->{$fields[$j]}{$q}=1 if $e[$j] }
                next if $e[4] || $e[5];
                $r->{compatible}{$q}=1;
                $r->{compatible_old}{$q}=1 if $e[1];
                $r->{compatible_near}{$q}=1 if $e[1] || $e[2];
                $r->{old_log}{$q}=1 if $e[1] && $log;
                $r->{old_frame}{$q}=1 if $e[1] && $frame;
                $r->{old_callee}{$q}=1 if $e[1] && $callee[0];
            }
        }
    }
    close $out or die $!;
    die 'incomplete' if keys(%points) || keys(%seen)!=6*($strict?246:$pilot?8:972) || (!$pilot && keys(%diffs)!=265);
    my @summary=(qw(reports reached assessed),@fields,qw(compatible compatible_old compatible_near old_log old_frame old_callee));
    print join(',',qw(group mode rule),@summary),"\n";
    for my $name (sort keys %total) {
        $counts{$name}{reports}=$total{$name};
        print join(',',$name,map { scalar keys %{$counts{$name}{$_}//{}} } @summary),"\n";
    }
}
main(@ARGV) unless caller;
1;
